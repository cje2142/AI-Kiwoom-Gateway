using System.Net;
using System.Text;
using System.Text.Json;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class LocalStatusServer : IAsyncDisposable
{
    private readonly HttpListener _listener = new();
    private readonly AdapterStateStore _state;
    private readonly FuturesRealtimeEventStore _realtime;
    private readonly StockRealtimeEventStore _stockRealtime;
    private readonly AdapterOptions _options;
    private readonly ResearchHistoryProbeBridge _research;
    private readonly CancellationTokenSource _cts = new();
    private Task? _loop;

    public LocalStatusServer(
        AdapterOptions options,
        AdapterStateStore state,
        FuturesRealtimeEventStore realtime,
        StockRealtimeEventStore stockRealtime,
        ResearchHistoryProbeBridge research)
    {
        _options = options;
        _state = state;
        _realtime = realtime;
        _stockRealtime = stockRealtime;
        _research = research;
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
                "/futures/realtime/events" => QueryRealtimeEvents(context.Request),
                "/stocks/realtime/status" => _stockRealtime.Status(),
                "/stocks/realtime/latest" => _stockRealtime.Snapshot(),
                "/stocks/realtime/events" => QueryStockRealtimeEvents(context.Request),
                "/research/futures/history-probe" => await QueryResearchHistoryAsync(context.Request, status),
                _ => new { error = "not_found" }
            };

            await WriteJsonAsync(
                context,
                path is "/health"
                    or "/status"
                    or "/futures/front"
                    or "/futures/realtime/latest"
                    or "/futures/realtime/events"
                    or "/stocks/realtime/status"
                    or "/stocks/realtime/latest"
                    or "/stocks/realtime/events"
                    or "/research/futures/history-probe"
                    ? 200
                    : 404,
                body);
        }
        catch
        {
            try { context.Response.Abort(); } catch { }
        }
    }


    private async Task<object> QueryResearchHistoryAsync(
        HttpListenerRequest request,
        AdapterStatus status)
    {
        if (!_options.ResearchHistoryProbe)
            return new { error = "research_history_probe_disabled" };
        if (!status.Connected || status.State != "READY")
            return new { error = "adapter_not_ready" };

        var timeUnit = request.QueryString["time_unit"] ?? "1";
        var timeSearch = request.QueryString["time_search"]
            ?? DateTime.Now.ToString("HHmmss");
        var chartTimeUnit = request.QueryString["chart_time_unit"] ?? "5";
        var orderbookUnits = new[] { "00", "1", "5", "10", "15", "30", "0" };
        var chartUnits = new[] { "1", "3", "5", "10", "15", "30", "60", "120" };

        if (!orderbookUnits.Contains(timeUnit, StringComparer.Ordinal))
            return new { error = "invalid_time_unit" };
        if (!chartUnits.Contains(chartTimeUnit, StringComparer.Ordinal))
            return new { error = "invalid_chart_time_unit" };
        if (timeSearch.Length != 6 || !timeSearch.All(char.IsDigit)
            || int.Parse(timeSearch.Substring(0, 2)) > 23
            || int.Parse(timeSearch.Substring(2, 2)) > 59
            || int.Parse(timeSearch.Substring(4, 2)) > 59)
            return new { error = "invalid_time_search" };

        return await _research.RunAsync(timeUnit, timeSearch, chartTimeUnit);
    }

    private object QueryRealtimeEvents(HttpListenerRequest request)
    {
        long after = 0;
        int limit = 500;

        var afterRaw = request.QueryString["after_sequence"];
        if (!string.IsNullOrWhiteSpace(afterRaw) && !long.TryParse(afterRaw, out after))
            return new { error = "invalid_after_sequence" };

        var limitRaw = request.QueryString["limit"];
        if (!string.IsNullOrWhiteSpace(limitRaw) && !int.TryParse(limitRaw, out limit))
            return new { error = "invalid_limit" };

        if (after < 0 || limit is < 1 or > 1000)
            return new { error = "invalid_query_range" };

        return _realtime.QueryAfter(after, limit);
    }


    private object QueryStockRealtimeEvents(HttpListenerRequest request)
    {
        long after = 0;
        int limit = 500;

        var afterRaw = request.QueryString["after_sequence"];
        if (!string.IsNullOrWhiteSpace(afterRaw) && !long.TryParse(afterRaw, out after))
            return new { error = "invalid_after_sequence" };

        var limitRaw = request.QueryString["limit"];
        if (!string.IsNullOrWhiteSpace(limitRaw) && !int.TryParse(limitRaw, out limit))
            return new { error = "invalid_limit" };

        if (after < 0 || limit is < 1 or > 1000)
            return new { error = "invalid_query_range" };

        return _stockRealtime.QueryAfter(after, limit);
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
