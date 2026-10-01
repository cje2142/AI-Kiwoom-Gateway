using System.Text.Json;
using KHOpenApi.NET;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class F5HistoricalProbe
{
    internal static async Task<object> RunOpt50015Async(
        AxKHOpenAPI api,
        string symbol,
        string timeUnit = "1",
        int maxPages = 5)
    {
        if (maxPages is < 1 or > 20)
            throw new ArgumentOutOfRangeException(nameof(maxPages));

        var rows = new List<Dictionary<string, string>>();
        var pageContinuations = new List<string>();
        var pageRowCounts = new List<int>();
        var requestMessages = new List<string>();
        int requestRet = 0;
        string continuation = "";
        int pageCount = 0;
        int prevNext = 0;

        while (pageCount < maxPages)
        {
            api.SetInputValue("종목코드", symbol);
            api.SetInputValue("시간단위", timeUnit);

            string currentContinuation = "";
            int pageRows = 0;

            var (ret, msg) = await api.CommRqDataAsync(
                "F5_HIST_OPT50015",
                "opt50015",
                prevNext,
                "5815",
                e =>
                {
                    currentContinuation = e.sPrevNext ?? "";
                    int count = api.GetRepeatCnt(e.sTrCode, e.sRQName);
                    pageRows = count;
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

            requestRet = ret;
            requestMessages.Add(msg ?? "");
            continuation = currentContinuation;
            pageContinuations.Add(currentContinuation);
            pageRowCounts.Add(pageRows);
            pageCount++;

            if (ret != 0 || currentContinuation != "2")
                break;

            prevNext = 2;
            await Task.Delay(1000);
        }

        return new
        {
            schema_version = "f5-openapi-plus-opt50015-probe-0.2",
            tr_code = "opt50015",
            symbol,
            time_unit = timeUnit,
            max_pages = maxPages,
            page_count = pageCount,
            page_row_counts = pageRowCounts,
            page_continuations = pageContinuations,
            request_ret = requestRet,
            request_messages = requestMessages,
            continuation,
            hit_page_limit = continuation == "2" && pageCount >= maxPages,
            row_count = rows.Count,
            rows,
            read_only = true,
            execution_enabled = false,
            validation_state = requestRet == 0 && rows.Count > 0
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
