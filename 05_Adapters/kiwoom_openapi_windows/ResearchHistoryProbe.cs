using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class ResearchHistoryProbe
{
    private static long _requestSequence;
    // Shared across both TRs and all probes. A timed-out caller must not release
    // the OCX input/request path while CommRqDataAsync is still unresolved.
    private static readonly ExclusiveAsyncRequestGate OcxRequestGate = new();
    private const int MaxOpt50029RowsPerPage = 900;
    private const int MaxCapturedOpt50011RowsPerPage = BoundedHistoryPager.MaximumTotalRows;

    internal static async Task<object> RunAsync(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit,
        string timeSearch,
        string chartTimeUnit)
    {
        if (api.GetConnectState() != 1)
            return new { error = "openapi_not_connected" };

        var orderbook = await RunOpt50011Async(api, symbol, timeUnit);
        if (!orderbook.Complete)
        {
            return new
            {
                schema_version = "gateway-research-history-probe-0.2",
                symbol,
                time_unit = timeUnit,
                time_search = timeSearch,
                time_search_applied = false,
                minute_chart_time_unit = chartTimeUnit,
                orderbook = ToTrResponse("opt50011", timeUnit, orderbook),
                minute_chart = SkippedOpt50029(chartTimeUnit),
                complete = false,
                status = orderbook.Status == "ERROR" ? "ERROR" : "INCOMPLETE",
                read_only = true,
                execution_enabled = false
            };
        }

        // Preserve the existing inter-TR pause and serialize the entire probe in the bridge.
        await Task.Delay(BoundedHistoryPager.MinimumPageDelayMilliseconds);
        var minute = await RunOpt50029Async(api, symbol, chartTimeUnit);
        var complete = orderbook.Complete && minute.Complete;

        return new
        {
            schema_version = "gateway-research-history-probe-0.2",
            symbol,
            time_unit = timeUnit,
            time_search = timeSearch,
            // KOA Studio marks opt50011's 시간검색 input unsupported/blank.
            // time_search is retained as a consumer-side target selector only.
            time_search_applied = false,
            minute_chart_time_unit = chartTimeUnit,
            orderbook = ToTrResponse("opt50011", timeUnit, orderbook),
            minute_chart = ToTrResponse("opt50029", chartTimeUnit, minute),
            complete,
            status = complete
                ? "COMPLETE"
                : orderbook.Status == "ERROR" || minute.Status == "ERROR"
                    ? "ERROR"
                    : "INCOMPLETE",
            read_only = true,
            execution_enabled = false
        };
    }

    private static async Task<HistoryPageCollection<Dictionary<string, string>>> RunOpt50011Async(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit)
    {
        // Every page re-applies identical query inputs immediately before CommRqDataAsync.
        // Do not set opt50011 "시간검색": KOA StudioSA 2.34 marks it unsupported/blank.
        return await BoundedHistoryPager.CollectAsync(
            prevNext => FetchOpt50011PageAsync(api, symbol, timeUnit, prevNext, MaxCapturedOpt50011RowsPerPage),
            // Quote timestamps may repeat for distinct states; deduplicate only exact full-row repeats until KOA proves a stable row identity.
            row => Fingerprint(row),
            Fingerprint,
            ValidateOrderbookRow,
            MaxCapturedOpt50011RowsPerPage);
    }

    private static Task<HistoryRequestPage<Dictionary<string, string>>> FetchOpt50011PageAsync(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit,
        int prevNext,
        int maxCaptureRows)
        => OcxRequestGate.RunAsync(async () =>
        {
            api.SetInputValue("종목코드", symbol);
            api.SetInputValue("시간단위", timeUnit);
            var rows = new List<Dictionary<string, string>>();
            var continuation = "";
            var callbackReceived = false;
            var reportedRowCount = 0;
            string? pageError = null;
            var requestName = NextRequestName("R50011");
            var (ret, msg) = await CommRqDataUntilCallbackAsync(
                api,
                requestName,
                "opt50011",
                prevNext,
                "5911",
                e =>
                {
                    callbackReceived = true;
                    if (!StringComparer.Ordinal.Equals(e.sRQName, requestName)
                        || !StringComparer.OrdinalIgnoreCase.Equals(e.sTrCode, "opt50011"))
                    {
                        pageError = "callback_identity_mismatch";
                        return;
                    }
                    continuation = e.sPrevNext ?? "";
                    var count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                    reportedRowCount = count;
                    if (count < 0)
                    {
                        pageError = "invalid_repeat_count";
                        return;
                    }

                    // Capture at most cap+1 rows; cap+1 lets the pager reject overflow
                    // without materializing an unbounded callback result.
                    var captureCount = Math.Min(count, maxCaptureRows + 1);
                    for (var i = 0; i < captureCount; i++)
                    {
                        rows.Add(new Dictionary<string, string>
                        {
                            ["호가시간"] = Get(api, e, i, "호가시간"),
                            ["매도호가수량"] = Get(api, e, i, "매도호가수량"),
                            ["최우선매도호가"] = Get(api, e, i, "최우선매도호가"),
                            ["매수호가수량"] = Get(api, e, i, "매수호가수량"),
                            ["최우선매수호가"] = Get(api, e, i, "최우선매수호가"),
                            ["호가순잔량"] = Get(api, e, i, "호가순잔량"),
                            ["매도호가총잔량"] = Get(api, e, i, "매도호가총잔량"),
                            ["매수호가총잔량"] = Get(api, e, i, "매수호가총잔량"),
                            ["순매수잔량"] = Get(api, e, i, "순매수잔량")
                        });
                    }
                });

            return new HistoryRequestPage<Dictionary<string, string>>(
                ret, msg, callbackReceived, continuation, rows, pageError, reportedRowCount);

        }, TimeSpan.FromMilliseconds(BoundedHistoryPager.RequestTimeoutMilliseconds));

    private static async Task<HistoryPageCollection<Dictionary<string, string>>> RunOpt50029Async(
        AxKHOpenAPI api,
        string symbol,
        string chartTimeUnit)
    {
        return await BoundedHistoryPager.CollectAsync(
            prevNext => FetchOpt50029PageAsync(api, symbol, chartTimeUnit, prevNext, MaxOpt50029RowsPerPage),
            row => chartTimeUnit + "\u001f" + row["체결시간"],
            Fingerprint,
            ValidateMinuteRow,
            MaxOpt50029RowsPerPage);
    }

    private static Task<HistoryRequestPage<Dictionary<string, string>>> FetchOpt50029PageAsync(
        AxKHOpenAPI api,
        string symbol,
        string chartTimeUnit,
        int prevNext,
        int maxCaptureRows)
        => OcxRequestGate.RunAsync(async () =>
        {
            api.SetInputValue("종목코드", symbol);
            api.SetInputValue("시간단위", chartTimeUnit);
            var rows = new List<Dictionary<string, string>>();
            var continuation = "";
            var callbackReceived = false;
            var reportedRowCount = 0;
            string? pageError = null;
            var requestName = NextRequestName("R50029");
            var (ret, msg) = await CommRqDataUntilCallbackAsync(
                api,
                requestName,
                "opt50029",
                prevNext,
                "5929",
                e =>
                {
                    callbackReceived = true;
                    if (!StringComparer.Ordinal.Equals(e.sRQName, requestName)
                        || !StringComparer.OrdinalIgnoreCase.Equals(e.sTrCode, "opt50029"))
                    {
                        pageError = "callback_identity_mismatch";
                        return;
                    }
                    continuation = e.sPrevNext ?? "";
                    var count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                    reportedRowCount = count;
                    if (count < 0)
                    {
                        pageError = "invalid_repeat_count";
                        return;
                    }

                    var captureCount = Math.Min(count, maxCaptureRows + 1);
                    for (var i = 0; i < captureCount; i++)
                    {
                        rows.Add(new Dictionary<string, string>
                        {
                            ["현재가"] = Get(api, e, i, "현재가"),
                            ["거래량"] = Get(api, e, i, "거래량"),
                            ["체결시간"] = Get(api, e, i, "체결시간"),
                            ["시가"] = Get(api, e, i, "시가"),
                            ["고가"] = Get(api, e, i, "고가"),
                            ["저가"] = Get(api, e, i, "저가"),
                            ["전일종가"] = Get(api, e, i, "전일종가")
                        });
                    }
                });

            return new HistoryRequestPage<Dictionary<string, string>>(
                ret, msg, callbackReceived, continuation, rows, pageError, reportedRowCount);

        }, TimeSpan.FromMilliseconds(BoundedHistoryPager.RequestTimeoutMilliseconds));

    private static object ToTrResponse(
        string trCode,
        string timeUnit,
        HistoryPageCollection<Dictionary<string, string>> result) =>
        new
        {
            tr_code = trCode,
            time_unit = timeUnit,
            request_ret = result.RequestReturnCode,
            request_message = result.RequestMessage,
            continuation = result.Continuation,
            row_count = result.Complete ? result.Rows.Count : 0,
            rows = result.Complete
                ? result.Rows.ToArray()
                : Array.Empty<Dictionary<string, string>>(),
            complete = result.Complete,
            status = result.Status,
            error_code = result.ErrorCode,
            pages_fetched = result.PagesFetched,
            raw_row_count = result.RawRowCount,
            unique_row_count = result.UniqueRowCount,
            duplicate_row_count = result.DuplicateRowCount,
            conflicting_duplicate_count = result.ConflictingDuplicateCount,
            continuation_remaining = result.Complete ? "0" : result.Continuation
        };

    private static object SkippedOpt50029(string timeUnit) => new
    {
        tr_code = "opt50029",
        time_unit = timeUnit,
        request_ret = -1,
        request_message = "Not requested because opt50011 did not complete.",
        continuation = "",
        row_count = 0,
        rows = Array.Empty<Dictionary<string, string>>(),
        complete = false,
        status = "ERROR",
        error_code = "skipped_after_orderbook_incomplete",
        pages_fetched = 0,
        raw_row_count = 0,
        unique_row_count = 0,
        duplicate_row_count = 0,
        conflicting_duplicate_count = 0,
        continuation_remaining = "unknown"
    };

    private static string Fingerprint(Dictionary<string, string> row) =>
        string.Join("\u001f", row
            .OrderBy(pair => pair.Key, StringComparer.Ordinal)
            .Select(pair => pair.Key + "\u001e" + pair.Value));

    private static string? ValidateOrderbookRow(Dictionary<string, string> row)
    {
        if (!row.TryGetValue("호가시간", out var time) || string.IsNullOrWhiteSpace(time))
            return "missing_호가시간";
        if (!row.TryGetValue("매도호가총잔량", out var ask) || string.IsNullOrWhiteSpace(ask))
            return "missing_매도호가총잔량";
        if (!row.TryGetValue("매수호가총잔량", out var bid) || string.IsNullOrWhiteSpace(bid))
            return "missing_매수호가총잔량";
        return null;
    }

    private static string? ValidateMinuteRow(Dictionary<string, string> row)
    {
        if (!row.TryGetValue("체결시간", out var time) || string.IsNullOrWhiteSpace(time))
            return "missing_체결시간";
        if (!row.TryGetValue("현재가", out var price) || string.IsNullOrWhiteSpace(price))
            return "missing_현재가";
        return null;
    }

    // KHOpenApi.NET CommRqDataAsync internally times out at AsyncTimeOut and
    // removes its pending node. A later OnReceiveTrData would then arrive after
    // that wrapper has released its wait, so it cannot be used for quarantine.
    // This awaiter completes only on the matching TR callback (or immediate
    // CommRqData rejection). If no callback arrives, the outer pager may time out,
    // but this task and the OCX request gate remain pending: fail closed.
    private static async Task<(int ret, string msg)> CommRqDataUntilCallbackAsync(
        AxKHOpenAPI api,
        string requestName,
        string trCode,
        int prevNext,
        string screenNo,
        Action<_DKHOpenAPIEvents_OnReceiveTrDataEvent> onReceive)
    {
        var completion = new TaskCompletionSource<(int ret, string msg)>(
            TaskCreationOptions.RunContinuationsAsynchronously);

        void HandleReceiveTrData(object sender, _DKHOpenAPIEvents_OnReceiveTrDataEvent e)
        {
            if (!StringComparer.Ordinal.Equals(e.sRQName, requestName))
                return;

            if (!StringComparer.OrdinalIgnoreCase.Equals(e.sTrCode, trCode)
                || !StringComparer.Ordinal.Equals(e.sScrNo, screenNo))
            {
                completion.TrySetException(new InvalidOperationException("callback_identity_mismatch"));
                return;
            }

            try
            {
                onReceive(e);
                completion.TrySetResult((0, string.Empty));
            }
            catch (Exception ex)
            {
                completion.TrySetException(ex);
            }
        }

        api.OnReceiveTrData += HandleReceiveTrData;
        try
        {
            var ret = api.CommRqData(requestName, trCode, prevNext, screenNo);
            if (ret != 0)
                return (ret, api.GetErrorMessage(ret));

            return await completion.Task;
        }
        finally
        {
            api.OnReceiveTrData -= HandleReceiveTrData;
        }
    }

    internal static string NextRequestName(string prefix) =>
        $"{prefix}_{Interlocked.Increment(ref _requestSequence):D10}";

    private static string Get(
        AxKHOpenAPI api,
        dynamic e,
        int index,
        string field)
        => api.GetCommData(e.sTrCode, e.sRQName, index, field)?.Trim() ?? "";
}
