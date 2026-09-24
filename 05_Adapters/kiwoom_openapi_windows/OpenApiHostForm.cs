using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class OpenApiHostForm : Form
{
    private readonly AdapterOptions _options;
    private readonly AdapterStateStore _state;
    private AxKHOpenAPI? _api;
    private readonly Label _label = new()
    {
        Dock = DockStyle.Fill,
        AutoSize = false,
        TextAlign = ContentAlignment.MiddleCenter
    };

    public OpenApiHostForm(AdapterOptions options, AdapterStateStore state)
    {
        _options = options;
        _state = state;
        Text = "AI Kiwoom OpenAPI+ Windows Adapter v0.1";
        Width = 640;
        Height = 220;
        Controls.Add(_label);
        Shown += OnShown;
        FormClosed += (_, _) => DisposeApi();
    }

    private async void OnShown(object? sender, EventArgs e)
    {
        try
        {
            _api = new AxKHOpenAPI(Handle);
            _api.AsyncTimeOut = 15000;

            _state.Update(s => s with
            {
                State = _api.Created ? "OCX_READY" : "ERROR",
                OcxCreated = _api.Created,
                LastError = _api.Created ? null : "OCX_CREATE_FAILED"
            });
            RefreshLabel();

            if (!_api.Created || !_options.LoginRequested)
                return;

            _state.Update(s => s with { State = "LOGIN_REQUESTED" });
            RefreshLabel();

            var (ret, msg) = await _api.CommConnectAsync();
            if (ret != 0)
            {
                _state.Update(s => s with
                {
                    State = "ERROR",
                    Connected = false,
                    LastError = $"LOGIN_FAILED:{ret}:{msg}"
                });
                RefreshLabel();
                return;
            }

            string server = _api.GetLoginInfo("GetServerGubun") == "1"
                ? "DEMO"
                : "PRODUCTION";
            string frontCode = _api.GetFutureCodeByIndex(0)?.Trim() ?? "";
            string? frontName = null;
            if (!string.IsNullOrWhiteSpace(frontCode))
            {
                try { frontName = _api.GetMasterCodeName(frontCode)?.Trim(); }
                catch { }
            }

            _state.Update(s => s with
            {
                State = "READY",
                Connected = _api.GetConnectState() == 1,
                ServerType = server,
                FrontFutureCode = string.IsNullOrWhiteSpace(frontCode) ? null : frontCode,
                FrontFutureName = string.IsNullOrWhiteSpace(frontName) ? null : frontName,
                LastError = null
            });
            RefreshLabel();
        }
        catch (Exception ex)
        {
            _state.Update(s => s with
            {
                State = "ERROR",
                Connected = false,
                LastError = ex.GetType().Name
            });
            RefreshLabel();
        }
    }

    private void RefreshLabel()
    {
        var s = _state.Snapshot();
        _label.Text =
            $"State: {s.State}\r\n" +
            $"OCX: {s.OcxCreated} / Connected: {s.Connected}\r\n" +
            $"Front Future: {s.FrontFutureCode ?? "(pending)"}\r\n" +
            $"Execution: DISABLED";
    }

    private void DisposeApi()
    {
        _api = null;
    }
}
