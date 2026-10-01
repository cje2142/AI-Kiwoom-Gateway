using System.Text.Json;
using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class F5HistoricalProbe
{
    internal static async Task<object> RunOpt50015Async(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit = "1")
    {
        var rows = new List<Dictionary<string, string>>();
        string preNext = "";
        api.SetInputValue("종목코드", symbol);
        api.SetInputValue("시간단위", timeUnit);

        var (ret, msg) = await api.CommRqDataAsync(
            "F5_HIST_OPT50015",
            "opt50015",
            0,
            "5815",
            e =>
            {
                preNext = e.sPrevNext ?? "";
                int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                for (int i = 0; i < count; i++)
                {
                    rows.Add(new Dictionary<string, string>
                    {
                        ["현재가"] = api.GetCommData(e.sTrCode, e.sRQName, i, "현재가")?.Trim() ?? "",
                        ["체결시간"] = api.GetCommData(e.sTrCode, e.sRQName, i, "체결시간")?.Trim() ?? "",
                        ["미결제약정"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제약정")?.Trim() ?? "",
                        ["미결제증감"] = api.GetCommData(e.sTrCode, e.sRQName, i, "미결제증감")?.Trim() ?? "",
                    });
                }
            });

        return new
        {
            schema_version = "f5-openapi-plus-opt50015-probe-0.1",
            tr_code = "opt50015",
            symbol,
            time_unit = timeUnit,
            request_ret = ret,
            request_message = msg,
            continuation = preNext,
            row_count = rows.Count,
            rows,
            read_only = true,
            execution_enabled = false,
            validation_state = ret == 0 && rows.Count > 0
                ? "RAW_PROBE_CAPTURED_UNVERIFIED"
                : "PROBE_FAILED_OR_EMPTY"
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
