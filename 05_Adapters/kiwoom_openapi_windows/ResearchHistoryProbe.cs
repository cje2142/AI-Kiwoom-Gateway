using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class ResearchHistoryProbe
{
    internal static async Task<object> RunAsync(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit,
        string timeSearch)
    {
        if (api.GetConnectState() != 1)
            return new { error = "openapi_not_connected" };

        var orderbook = await RunOpt50011Async(api, symbol, timeUnit, timeSearch);
        await Task.Delay(1000);
        var minute = await RunOpt50029Async(api, symbol);

        return new
        {
            schema_version = "gateway-research-history-probe-0.1",
            symbol,
            time_unit = timeUnit,
            time_search = timeSearch,
            orderbook,
            minute_chart = minute,
            read_only = true,
            execution_enabled = false
        };
    }

    private static async Task<object> RunOpt50011Async(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit,
        string timeSearch)
    {
        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", timeUnit);
        api.SetInputValue("시간검색", timeSearch);

        var rows = new List<Dictionary<string, string>>();
        string continuation = "";
        var (ret, msg) = await api.CommRqDataAsync(
            "RESEARCH_OPT50011",
            "opt50011",
            0,
            "5911",
            e =>
            {
                continuation = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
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

        return new
        {
            tr_code = "opt50011",
            request_ret = ret,
            request_message = msg,
            continuation,
            row_count = rows.Count,
            rows
        };
    }

    private static async Task<object> RunOpt50029Async(AxKHOpenAPI api, string symbol)
    {
        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", "5");

        var rows = new List<Dictionary<string, string>>();
        string continuation = "";
        var (ret, msg) = await api.CommRqDataAsync(
            "RESEARCH_OPT50029",
            "opt50029",
            0,
            "5929",
            e =>
            {
                continuation = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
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

        return new
        {
            tr_code = "opt50029",
            request_ret = ret,
            request_message = msg,
            continuation,
            row_count = rows.Count,
            rows
        };
    }

    private static string Get(
        AxKHOpenAPI api,
        dynamic e,
        int index,
        string field)
        => api.GetCommData(e.sTrCode, e.sRQName, index, field)?.Trim() ?? "";
}
