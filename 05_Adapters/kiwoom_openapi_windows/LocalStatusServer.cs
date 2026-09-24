using System.Net;
using System.Text;
using System.Text.Json;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class LocalStatusServer : IAsyncDisposable
{
    private readonly HttpListener _listener = new();
    private readonly AdapterStateStore _state;
    private readonly FuturesRealtimeEventStore _realtime;
    private readonly CancellationTokenSource _cts = new();
    private Task? _loop;

    public LocalStatusServer(
        AdapterOptions options,
        AdapterStateStore state,
        FuturesRealtimeEventStore realtime)
    {
        _state = state;
        _realtime = realtime;
        var host = options.BindHost == "localhost" ? "localhost" : "127.0.0.1";
        _listener.Prefixes.Add($"http://{host}:{options.Port}/");
    }

    public void Start()
    {
        _listener.Start();
        _loop = Task.Run(() => LoopAsync(_cts.Token));
    }

    private async Task LoopAsync(CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            HttpListenerContext context;
            try
            {
                context = await _listener.GetContextAsync().WaitAsync(cancellationToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (HttpListenerException) when (cancellationToken.IsCancellationRequested)
            {
                break;
            }

            _ = Task.Run(() => HandleAsync(context), cancellationToken);
        }
    }

    private async Task HandleAsync(HttpListenerContext context)
    {
        try
        {
            if (context.Request.HttpMethod != "GET")
            {
                await WriteJsonAsync(context, 405, new { error = "read_only_get_only" });
                return;
            }

            var path = context.Request.Url?.AbsolutePath ?? "/";
            var status = _state.Snapshot();

            object body = path switch
            {
                "/health" => new
                {
                    ok = status.State != "ERROR",
                    status.State,
                    status.OcxCreated,
                    status.Connected,
                    status.ExecutionEnabled
                },
                "/status" => status,
                "/futures/front" => new
                {
                    symbol = status.FrontFutureCode,
                    name = status.FrontFutureName,
                    verification = status.FrontFutureCode is null
                        ? "MISSING"
                        : "DIRECT_RUNTIME_DISCOVERED"
                },
                "/futures/realtime/latest" => _realtime.Snapshot(),
                _ => new { error = "not_found" }
            };

            await WriteJsonAsync(
                context,
                path is "/health" or "/status" or "/futures/front" or "/futures/realtime/latest"
                    ? 200
                    : 404,
                body);
        }
        catch
        {
            try { context.Response.Abort(); } catch { }
        }
    }

    private static async Task WriteJsonAsync(
        HttpListenerContext context,
        int statusCode,
        object value)
    {
        var json = JsonSerializer.Serialize(value);
        var bytes = Encoding.UTF8.GetBytes(json);
        context.Response.StatusCode = statusCode;
        context.Response.ContentType = "application/json; charset=utf-8";
        context.Response.ContentLength64 = bytes.Length;
        await context.Response.OutputStream.WriteAsync(bytes);
        context.Response.Close();
    }

    public async ValueTask DisposeAsync()
    {
        _cts.Cancel();
        if (_listener.IsListening)
            _listener.Stop();
        if (_loop is not null)
        {
            try { await _loop; } catch { }
        }
        _listener.Close();
        _cts.Dispose();
    }
}
