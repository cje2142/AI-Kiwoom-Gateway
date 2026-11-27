using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class OpenApiHostForm : Form
{
    private readonly AdapterOptions _options;
    private readonly AdapterStateStore _state;
    private readonly FuturesRealtimeEventStore _realtime;
    private readonly StockRealtimeEventStore _stockRealtime;
    private readonly ResearchHistoryProbeBridge _research;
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
        FuturesRealtimeEventStore realtime,
        StockRealtimeEventStore stockRealtime,
        ResearchHistoryProbeBridge research)
    {
        _options = options;
        _state = state;
        _realtime = realtime;
        _stockRealtime = stockRealtime;
        _research = research;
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
            if (_options.ResearchHistoryProbe)
                _research.Bind(RunResearchHistoryProbeOnUiThreadAsync);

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
            int? setRealRegReturnCode = null;
            if (!string.IsNullOrWhiteSpace(frontCode))
            {
                setRealRegReturnCode = _api.SetRealReg(
                    FuturesRealtimeSpec.ScreenNo,
                    frontCode,
                    FuturesRealtimeSpec.AllFidsCsv,
                    "0");
                realtimeRegistered = setRealRegReturnCode == 0;
            }

            // Stock realtime remains disabled unless an explicit symbol list is supplied.
            if (_options.StockSymbols.Length > 0)
            {
                var stockReturnCode = _api.SetRealReg(
                    StockRealtimeSpec.ScreenNo,
                    string.Join(";", _options.StockSymbols),
                    StockRealtimeSpec.AllFidsCsv,
                    "0");
                _stockRealtime.SetRegistrationResult(stockReturnCode);
            }

            _state.Update(s => s with
            {
                State = "READY",
                Connected = _api.GetConnectState() == 1,
                ServerType = server,
                FrontFutureCode = string.IsNullOrWhiteSpace(frontCode) ? null : frontCode,
                FrontFutureName = string.IsNullOrWhiteSpace(frontName) ? null : frontName,
                RealtimeRegistered = realtimeRegistered,
                SetRealRegReturnCode = setRealRegReturnCode,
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


    private Task<object> RunResearchHistoryProbeOnUiThreadAsync(
        string timeUnit,
        string timeSearch,
        string chartTimeUnit)
    {
        var tcs = new TaskCompletionSource<object>(
            TaskCreationOptions.RunContinuationsAsynchronously);

        BeginInvoke(async () =>
        {
            try
            {
                var api = _api;
                var status = _state.Snapshot();
                if (api is null || !status.Connected || string.IsNullOrWhiteSpace(status.FrontFutureCode))
                {
                    tcs.TrySetResult(new { error = "adapter_not_ready" });
                    return;
                }

                var result = await ResearchHistoryProbe.RunAsync(
                    api,
                    status.FrontFutureCode!,
                    timeUnit,
                    timeSearch,
                    chartTimeUnit);
                tcs.TrySetResult(result);
            }
            catch (Exception ex)
            {
                tcs.TrySetResult(new { error = ex.GetType().Name + ":" + ex.Message });
            }
        });

        return tcs.Task;
    }

    private void Api_OnReceiveRealData(
        object sender,
        _DKHOpenAPIEvents_OnReceiveRealDataEvent e)
    {
        var api = _api;
        if (api is null)
            return;

        _state.RecordRawRealtimeCallback(e.sRealType, e.sRealKey);

        if (StockRealtimeSpec.Classify(e.sRealType) != "UNSUPPORTED")
        {
            var stockValue = StockRealtimeExtractor.Extract(
                e.sRealKey,
                e.sRealType,
                fid => api.GetCommRealData(e.sRealKey, fid),
                _stockRealtime.NextSequence());
            if (stockValue is not null)
            {
                _stockRealtime.Publish(stockValue);
                _state.Update(s => s with
                {
                    LastRealtimeAt = stockValue.ReceivedAt,
                    LastError = null
                });
            }
            return;
        }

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
                if (_options.StockSymbols.Length > 0)
                    _api.SetRealRemove(StockRealtimeSpec.ScreenNo, "ALL");
            }
            catch
            {
            }
        }
        _api = null;
    }
}

