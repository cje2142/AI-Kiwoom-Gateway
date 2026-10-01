using System.Text.Json;
using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class F5RolloverProbe
{
    internal static async Task<object> RunAsync(
        AxKHOpenAPI api,
        string symbol,
        string asOfDate)
    {
        var opt50015 = await RunOpt50015Async(api, symbol, asOfDate);
        await Task.Delay(1000);
        var opt50007 = await RunOpt50007Async(api, symbol);
        await Task.Delay(1000);
        var opt50016 = await RunOpt50016Async(api, symbol, asOfDate);

        return new
        {
            schema_version = "f5-rollover-semantics-probe-0.1",
            symbol,
            as_of_date = asOfDate,
            input_semantics = new
            {
                opt50015_time_unit = "YYYYMMDD",
                opt50007_time_unit = "0=day",
                opt50007_time_search = "unsupported/blank",
                opt50016_time_unit = "YYYYMMDD"
            },
            opt50015,
            opt50007,
            opt50016,
            read_only = true,
            execution_enabled = false,
            validation_state = "RAW_ROLLOVER_PROBE_CAPTURED_UNVERIFIED"
        };
    }

    private static async Task<object> RunOpt50015Async(
        AxKHOpenAPI api,
        string symbol,
        string asOfDate)
    {
        var rows = new List<Dictionary<string, string>>();
        string continuation = "";

        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", asOfDate);

        var (ret, msg) = await api.CommRqDataAsync(
            "F5_ROLL_OPT50015",
            "opt50015",
            0,
            "5815",
            e =>
            {
                continuation = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
                {
                    rows.Add(new Dictionary<string, string>
                    {
                        ["현재가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "현재가")?.Trim() ?? "",
                        ["체결시간"] = api.GetCommData(e.sTrCode, e.sRQName, i, "체결시간")?.Trim() ?? "",
                        ["미결제약정"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제약정")?.Trim() ?? "",
                        ["미결제증감"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제증감")?.Trim() ?? ""
                    });
                }
            });

        return new
        {
            tr_code = "opt50015",
            time_unit_input = asOfDate,
            request_ret = ret,
            request_message = msg,
            continuation,
            row_count = rows.Count,
            rows
        };
    }

    private static async Task<object> RunOpt50007Async(
        AxKHOpenAPI api,
        string symbol)
    {
        var rows = new List<Dictionary<string, string>>();
        string continuation = "";

        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", "0");
        api.SetInputValue("시간검색", "");

        var (ret, msg) = await api.CommRqDataAsync(
            "F5_ROLL_OPT50007",
            "opt50007",
            0,
            "5817",
            e =>
            {
                continuation = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
                {
                    rows.Add(new Dictionary<string, string>
                    {
                        ["체결시간"] = api.GetCommData(e.sTrCode, e.sRQName, i, "체결시간")?.Trim() ?? "",
                        ["시가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "시가")?.Trim() ?? "",
                        ["고가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "고가")?.Trim() ?? "",
                        ["저가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "저가")?.Trim() ?? "",
                        ["현재가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "현재가")?.Trim() ?? "",
                        ["체결량"] = api.GetCommData(e.sTrCode, e.sRQName, i, "체결량")?.Trim() ?? "",
                        ["누적거래량"] = api.GetCommData(e.sTrCode, e.sRQName, i, "누적거래량")?.Trim() ?? "",
                        ["미결제약정"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제약정")?.Trim() ?? "",
                        ["미결제증감"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제증감")?.Trim() ?? "",
                        ["시장베이시스"] = api.GetCommData(e.sTrCode, e.sRQName, i, "시장베이시스")?.Trim() ?? "",
                        ["코스피200"] = api.GetCommData(e.sTrCode, e.sRQName, i, "코스피200")?.Trim() ?? "",
                        ["종목명"] = api.GetCommData(e.sTrCode, e.sRQName, i, "종목명")?.Trim() ?? ""
                    });
                }
            });

        return new
        {
            tr_code = "opt50007",
            time_unit_input = "0",
            time_search_input = "",
            request_ret = ret,
            request_message = msg,
            continuation,
            row_count = rows.Count,
            rows
        };
    }

    private static async Task<object> RunOpt50016Async(
        AxKHOpenAPI api,
        string symbol,
        string asOfDate)
    {
        var rows = new List<Dictionary<string, string>>();
        string continuation = "";

        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", asOfDate);

        var (ret, msg) = await api.CommRqDataAsync(
            "F5_ROLL_OPT50016",
            "opt50016",
            0,
            "5816",
            e =>
            {
                continuation = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
                {
                    rows.Add(new Dictionary<string, string>
                    {
                        ["체결시간"] = api.GetCommData(e.sTrCode, e.sRQName, i, "체결시간")?.Trim() ?? "",
                        ["현재가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "현재가")?.Trim() ?? "",
                        ["코스피200"] = api.GetCommData(e.sTrCode, e.sRQName, i, "코스피200")?.Trim() ?? "",
                        ["시장베이시스"] = api.GetCommData(e.sTrCode, e.sRQName, i, "시장베이시스")?.Trim() ?? "",
                        ["이론가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "이론가")?.Trim() ?? "",
                        ["괴리율"] = api.GetCommData(e.sTrCode, e.sRQName, i, "괴리율")?.Trim() ?? "",
                        ["거래량"] = api.GetCommData(e.sTrCode, e.sRQName, i, "거래량")?.Trim() ?? "",
                        ["시가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "시가")?.Trim() ?? ""
                    });
                }
            });

        return new
        {
            tr_code = "opt50016",
            time_unit_input = asOfDate,
            request_ret = ret,
            request_message = msg,
            continuation,
            row_count = rows.Count,
            rows
        };
    }

    internal static void WriteJson(string path, object value)
    {
        var full = Path.GetFullPath(path);
        Directory.CreateDirectory(Path.GetDirectoryName(full)!);
        File.WriteAllText(
            full,
            JsonSerializer.Serialize(value, new JsonSerializerOptions { WriteIndented = true }));
    }
}
