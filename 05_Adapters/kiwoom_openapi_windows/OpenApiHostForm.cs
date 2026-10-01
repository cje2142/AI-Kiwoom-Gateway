using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class OpenApiHostForm : Form
{
    private readonly AdapterOptions _options;
    private readonly AdapterStateStore _state;
    private readonly FuturesRealtimeEventStore _realtime;
    private AxKHOpenAPI? _api;
    private readonly Label _label = new()
    {
        Dock = DockStyle.Fill,
        AutoSize = false,
        TextAlign = ContentAlignment.MiddleCenter
    };

    public OpenApiHostForm(
        AdapterOptions options,
        AdapterStateStore state,
        FuturesRealtimeEventStore realtime)
    {
        _options = options;
        _state = state;
        _realtime = realtime;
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
            _api.OnReceiveRealData += Api_OnReceiveRealData;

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

            bool realtimeRegistered = false;
            if (!string.IsNullOrWhiteSpace(frontCode))
            {
                _api.SetRealReg(
                    FuturesRealtimeSpec.ScreenNo,
                    frontCode,
                    FuturesRealtimeSpec.AllFidsCsv,
                    "0");
                realtimeRegistered = true;
            }

            _state.Update(s => s with
            {
                State = "READY",
                Connected = _api.GetConnectState() == 1,
                ServerType = server,
                FrontFutureCode = string.IsNullOrWhiteSpace(frontCode) ? null : frontCode,
                FrontFutureName = string.IsNullOrWhiteSpace(frontName) ? null : frontName,
                RealtimeRegistered = realtimeRegistered,
                LastError = null
            });
            RefreshLabel();

            if (_options.F5HistoryProbe && !string.IsNullOrWhiteSpace(frontCode))
            {
                var probe = await F5HistoricalProbe.RunOpt50015Async(_api, frontCode);
                var output = _options.F5HistoryProbeOutput
                    ?? Path.Combine(
                        AppContext.BaseDirectory,
                        $"f5_opt50015_{DateTimeOffset.Now:yyyyMMdd_HHmmss}.json");
                F5HistoricalProbe.WriteJson(output, probe);
            }

            if (_options.F5RolloverProbe)
            {
                string symbol = _options.F5RolloverProbeSymbol
                    ?? frontCode;
                if (!string.IsNullOrWhiteSpace(symbol))
                {
                    string asOfDate = _options.F5RolloverProbeDate
                        ?? DateTimeOffset.Now.ToString("yyyyMMdd");
                    var probe = await F5RolloverProbe.RunAsync(_api, symbol, asOfDate);
                    var output = _options.F5RolloverProbeOutput
                        ?? Path.Combine(
                            AppContext.BaseDirectory,
                            $"f5_rollover_{DateTimeOffset.Now:yyyyMMdd_HHmmss}.json");
                    F5RolloverProbe.WriteJson(output, probe);
                }
            }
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

    private void Api_OnReceiveRealData(
        object sender,
        _DKHOpenAPIEvents_OnReceiveRealDataEvent e)
    {
        var api = _api;
        if (api is null)
            return;

        var sequence = _state.NextSequence();
        var value = FuturesRealtimeExtractor.Extract(
            e.sRealKey,
            e.sRealType,
            fid => api.GetCommRealData(e.sRealKey, fid),
            sequence);
        if (value is null)
            return;

        _realtime.Publish(value);
        _state.Update(s => s with
        {
            LastRealtimeAt = value.ReceivedAt,
            LastError = null
        });
    }

    private void RefreshLabel()
    {
        var s = _state.Snapshot();
        _label.Text =
            $"State: {s.State}\r\n" +
            $"OCX: {s.OcxCreated} / Connected: {s.Connected}\r\n" +
            $"Front Future: {s.FrontFutureCode ?? "(pending)"}\r\n" +
            $"Realtime: {s.RealtimeRegistered}\r\n" +
            $"Execution: DISABLED";
    }

    private void DisposeApi()
    {
        if (_api is not null)
        {
            try
            {
                _api.OnReceiveRealData -= Api_OnReceiveRealData;
                _api.SetRealRemove(FuturesRealtimeSpec.ScreenNo, "ALL");
            }
            catch
            {
            }
        }
        _api = null;
    }
}
