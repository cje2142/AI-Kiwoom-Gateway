namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record HistoryRequestPage<T>(
    int RequestReturnCode,
    string? RequestMessage,
    bool CallbackReceived,
    string Continuation,
    IReadOnlyList<T> Rows,
    string? PageError = null,
    int? ReportedRowCount = null);

internal sealed record HistoryPageCollection<T>(
    bool Complete,
    string Status,
    string? ErrorCode,
    int RequestReturnCode,
    string? RequestMessage,
    string Continuation,
    int PagesFetched,
    int RawRowCount,
    int UniqueRowCount,
    int DuplicateRowCount,
    int ConflictingDuplicateCount,
    IReadOnlyList<T> Rows);

internal static class BoundedHistoryPager
{
    // Local fail-closed policy bounds; these are not vendor aggregate limits.
    internal const int MaximumPages = 10;
    internal const int MaximumTotalRows = 10000;
    internal const int MinimumPageDelayMilliseconds = 1000;
    internal const int RequestTimeoutMilliseconds = 15000;

    internal static async Task<HistoryPageCollection<T>> CollectAsync<T>(
        Func<int, Task<HistoryRequestPage<T>>> requestPage,
        Func<T, string> identity,
        Func<T, string> fingerprint,
        Func<T, string?> validateRow,
        int maxRowsPerPage,
        int pageDelayMilliseconds = MinimumPageDelayMilliseconds,
        int requestTimeoutMilliseconds = RequestTimeoutMilliseconds)
    {
        ArgumentNullException.ThrowIfNull(requestPage);
        ArgumentNullException.ThrowIfNull(identity);
        ArgumentNullException.ThrowIfNull(fingerprint);
        ArgumentNullException.ThrowIfNull(validateRow);
        if (maxRowsPerPage < 0)
            throw new ArgumentOutOfRangeException(nameof(maxRowsPerPage));
        if (pageDelayMilliseconds < 0)
            throw new ArgumentOutOfRangeException(nameof(pageDelayMilliseconds));
        if (requestTimeoutMilliseconds <= 0)
            throw new ArgumentOutOfRangeException(nameof(requestTimeoutMilliseconds));

        var uniqueRows = new List<T>();
        var payloadByIdentity = new Dictionary<string, string>(StringComparer.Ordinal);
        var pagesFetched = 0;
        var rawRowCount = 0;
        var duplicateRowCount = 0;
        var conflictingDuplicateCount = 0;
        var requestReturnCode = 0;
        string? requestMessage = null;
        var continuation = "";
        var prevNext = 0;

        HistoryPageCollection<T> Fail(string status, string errorCode) =>
            new(
                false,
                status,
                errorCode,
                requestReturnCode,
                requestMessage,
                continuation,
                pagesFetched,
                rawRowCount,
                uniqueRows.Count,
                duplicateRowCount,
                conflictingDuplicateCount,
                Array.Empty<T>());

        for (var pageIndex = 0; pageIndex < MaximumPages; pageIndex++)
        {
            HistoryRequestPage<T> page;
            try
            {
                // Bound the wait even if the transport task does not finish. The
                // caller uses per-request names to prevent a late callback from
                // being accepted as the next page.
                page = await requestPage(prevNext)
                    .WaitAsync(TimeSpan.FromMilliseconds(requestTimeoutMilliseconds));
            }
            catch (TimeoutException)
            {
                return Fail("ERROR", "request_timeout");
            }
            catch (OperationCanceledException)
            {
                return Fail("ERROR", "request_cancelled");
            }
            catch (Exception ex)
            {
                return Fail("ERROR", "request_exception:" + ex.GetType().Name);
            }

            pagesFetched++;
            requestReturnCode = page.RequestReturnCode;
            requestMessage = page.RequestMessage;
            continuation = (page.Continuation ?? "").Trim();
            var reportedCount = page.ReportedRowCount ?? page.Rows.Count;
            if (reportedCount < 0)
                return Fail("ERROR", "invalid_reported_row_count");
            rawRowCount += reportedCount;

            if (requestReturnCode != 0)
                return Fail("ERROR", "request_failed");
            if (!page.CallbackReceived)
                return Fail("ERROR", "callback_missing");
            if (!string.IsNullOrWhiteSpace(page.PageError))
                return Fail("INCOMPLETE", page.PageError!);
            if (reportedCount > maxRowsPerPage || page.Rows.Count > maxRowsPerPage)
                return Fail("INCOMPLETE", "page_row_limit_exceeded");
            if (rawRowCount > MaximumTotalRows)
                return Fail("INCOMPLETE", "total_row_limit_exceeded");
            if (reportedCount != page.Rows.Count)
                return Fail("INCOMPLETE", "captured_row_count_mismatch");

            if (continuation == "2" && page.Rows.Count == 0)
                return Fail("INCOMPLETE", "empty_non_terminal_page");

            var addedThisPage = 0;
            foreach (var row in page.Rows)
            {
                string? validationError;
                string rowIdentity;
                string rowFingerprint;
                try
                {
                    validationError = validateRow(row);
                    if (!string.IsNullOrWhiteSpace(validationError))
                        return Fail("INCOMPLETE", "malformed_row:" + validationError);
                    rowIdentity = identity(row);
                    rowFingerprint = fingerprint(row);
                }
                catch (Exception ex)
                {
                    return Fail("ERROR", "row_validation_exception:" + ex.GetType().Name);
                }

                if (string.IsNullOrWhiteSpace(rowIdentity) || rowFingerprint is null)
                    return Fail("INCOMPLETE", "empty_row_identity_or_fingerprint");

                if (payloadByIdentity.TryGetValue(rowIdentity, out var priorFingerprint))
                {
                    if (StringComparer.Ordinal.Equals(priorFingerprint, rowFingerprint))
                    {
                        duplicateRowCount++;
                        continue;
                    }

                    conflictingDuplicateCount++;
                    return Fail("INCOMPLETE", "conflicting_duplicate_identity");
                }

                payloadByIdentity.Add(rowIdentity, rowFingerprint);
                uniqueRows.Add(row);
                addedThisPage++;
            }

            if (continuation == "2" && page.Rows.Count > 0 && addedThisPage == 0)
                return Fail("INCOMPLETE", "no_progress_page");

            if (continuation == "0")
            {
                return new HistoryPageCollection<T>(
                    true,
                    "COMPLETE",
                    null,
                    requestReturnCode,
                    requestMessage,
                    continuation,
                    pagesFetched,
                    rawRowCount,
                    uniqueRows.Count,
                    duplicateRowCount,
                    conflictingDuplicateCount,
                    uniqueRows.ToArray());
            }

            if (continuation != "2")
                return Fail("INCOMPLETE", "unknown_continuation_token");
            if (pageIndex == MaximumPages - 1)
                return Fail("INCOMPLETE", "maximum_pages_reached");

            if (pageDelayMilliseconds > 0)
                await Task.Delay(pageDelayMilliseconds);
            prevNext = 2;
        }

        return Fail("INCOMPLETE", "maximum_pages_reached");
    }

    // Runtime-free, deterministic checks execute the same page state machine.
    internal static string? SelfTestFailure()
    {
        static HistoryRequestPage<SampleRow> Page(
            string continuation,
            params SampleRow[] rows) =>
            new(0, "synthetic", true, continuation, rows);

        static HistoryPageCollection<SampleRow> Collect(
            Func<int, Task<HistoryRequestPage<SampleRow>>> fetch,
            int maxRowsPerPage = 100,
            int timeoutMilliseconds = RequestTimeoutMilliseconds) =>
            CollectAsync(
                fetch,
                row => row.Time,
                row => row.Payload,
                _ => null,
                maxRowsPerPage,
                pageDelayMilliseconds: 0,
                requestTimeoutMilliseconds: timeoutMilliseconds).GetAwaiter().GetResult();

        var calls = new List<int>();
        // The opt50011 production identity is the full-row fingerprint, not
        // timestamp alone. Exercise merge order with distinct quote states.
        var merged = CollectAsync(prev =>
        {
            calls.Add(prev);
            // Page content advances by request count; prevNext is 0 for the
            // first request and 2 for every continuation request.
            return Task.FromResult(calls.Count switch
            {
                1 => Page("2", new SampleRow("090500", "A"), new SampleRow("090600", "B")),
                2 => Page("2", new SampleRow("090700", "C")),
                3 => Page("0", new SampleRow("090800", "D")),
                _ => throw new InvalidOperationException("unexpected_page_request")
            });
        },
        row => row.Time + "\u001f" + row.Payload,
        row => row.Payload,
        _ => null,
        100,
        pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (!merged.Complete)
            return "multi_page_merge_order:complete:" + merged.Status + ":" + (merged.ErrorCode ?? "null");
        if (merged.PagesFetched != 3)
            return "multi_page_merge_order:pages:" + merged.PagesFetched;
        if (merged.RawRowCount != 4)
            return "multi_page_merge_order:raw:" + merged.RawRowCount;
        if (merged.UniqueRowCount != 4)
            return "multi_page_merge_order:unique:" + merged.UniqueRowCount;
        if (merged.DuplicateRowCount != 0)
            return "multi_page_merge_order:duplicates:" + merged.DuplicateRowCount;
        if (calls.Count != 3)
            return "multi_page_merge_order:calls_count:" + calls.Count;
        if (calls[0] != 0)
            return "multi_page_merge_order:call0:" + calls[0];
        if (calls[1] != 2)
            return "multi_page_merge_order:call1:" + calls[1];
        if (calls[2] != 2)
            return "multi_page_merge_order:call2:" + calls[2];
        if (merged.Rows.Count != 4)
            return "multi_page_merge_order:rows_count:" + merged.Rows.Count;
        if (merged.Rows[0].Time != "090500")
            return "multi_page_merge_order:first:" + merged.Rows[0].Time;
        if (merged.Rows[3].Time != "090800")
            return "multi_page_merge_order:last:" + merged.Rows[3].Time;

        var duplicate = Collect(prev => Task.FromResult(prev == 0
            ? Page("2", new SampleRow("090500", "A"))
            : Page("0", new SampleRow("090500", "A"))));
        if (!duplicate.Complete || duplicate.RawRowCount != 2
            || duplicate.UniqueRowCount != 1 || duplicate.DuplicateRowCount != 1)
            return "exact_duplicate_accounting";

        var conflict = Collect(prev => Task.FromResult(prev == 0
            ? Page("2", new SampleRow("090500", "A"))
            : Page("0", new SampleRow("090500", "B"))));
        if (conflict.Complete || conflict.ErrorCode != "conflicting_duplicate_identity"
            || conflict.UniqueRowCount != 1 || conflict.ConflictingDuplicateCount != 1
            || conflict.Rows.Count != 0)
            return "conflicting_duplicate_fail_closed";

        // Match the production opt50011 identity: distinct quote states that
        // share a timestamp are retained; exact full-row repeats are deduplicated.
        var distinctQuoteStates = CollectAsync(
            prev => Task.FromResult(prev == 0
                ? Page("2", new SampleRow("090500", "A"))
                : Page("0", new SampleRow("090500", "B"))),
            row => row.Time + "\u001f" + row.Payload,
            row => row.Payload,
            _ => null,
            100,
            pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (!distinctQuoteStates.Complete || distinctQuoteStates.UniqueRowCount != 2
            || distinctQuoteStates.DuplicateRowCount != 0)
            return "distinct_quote_states";

        var repeatedQuoteState = CollectAsync(
            prev => Task.FromResult(prev == 0
                ? Page("2", new SampleRow("090500", "A"))
                : Page("0", new SampleRow("090500", "A"))),
            row => row.Time + "\u001f" + row.Payload,
            row => row.Payload,
            _ => null,
            100,
            pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (!repeatedQuoteState.Complete || repeatedQuoteState.UniqueRowCount != 1
            || repeatedQuoteState.DuplicateRowCount != 1)
            return "repeated_quote_state_deduplication";

        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var cancelled = Collect(_ => Task.FromCanceled<HistoryRequestPage<SampleRow>>(cancellation.Token));
        if (cancelled.Complete || cancelled.Status != "ERROR"
            || cancelled.ErrorCode != "request_cancelled")
            return "cancellation";

        var totalRowOverflow = CollectAsync(
            _ => Task.FromResult(new HistoryRequestPage<SampleRow>(
                0, "synthetic", true, "0", new[] { new SampleRow("A", "A") },
                ReportedRowCount: MaximumTotalRows + 1)),
            row => row.Time,
            row => row.Payload,
            _ => null,
            MaximumTotalRows + 1,
            pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (totalRowOverflow.Complete || totalRowOverflow.ErrorCode != "total_row_limit_exceeded"
            || totalRowOverflow.RawRowCount != MaximumTotalRows + 1)
            return "aggregate_row_limit";

        var neverCompletes = new TaskCompletionSource<HistoryRequestPage<SampleRow>>(
            TaskCreationOptions.RunContinuationsAsynchronously);
        var timeout = Collect(_ => neverCompletes.Task, timeoutMilliseconds: 1);
        if (timeout.Complete || timeout.Status != "ERROR" || timeout.ErrorCode != "request_timeout")
            return "request_timeout";

        var requestException = Collect(_ => throw new InvalidOperationException("synthetic"));
        if (requestException.Complete || requestException.Status != "ERROR"
            || requestException.ErrorCode != "request_exception:InvalidOperationException")
            return "request_exception";

        var unknown = Collect(_ => Task.FromResult(Page("1", new SampleRow("A", "A"))));
        if (unknown.Complete || unknown.ErrorCode != "unknown_continuation_token")
            return "unknown_continuation";

        var emptyNonTerminal = Collect(_ => Task.FromResult(Page("2")));
        if (emptyNonTerminal.Complete || emptyNonTerminal.ErrorCode != "empty_non_terminal_page")
            return "empty_nonterminal_page";

        var emptyTerminal = Collect(_ => Task.FromResult(Page("0")));
        if (!emptyTerminal.Complete || emptyTerminal.UniqueRowCount != 0)
            return "empty_terminal_page";

        var repeatedPage = Collect(prev => Task.FromResult(prev == 0
            ? Page("2", new SampleRow("A", "A"))
            : Page("0", new SampleRow("A", "A"))));
        if (!repeatedPage.Complete || repeatedPage.DuplicateRowCount != 1
            || repeatedPage.UniqueRowCount != 1)
            return "repeated_page_deduplication";

        var noProgressPage = Collect(prev => Task.FromResult(
            prev == 0
                ? Page("2", new SampleRow("A", "A"))
                : Page("2", new SampleRow("A", "A"))));
        if (noProgressPage.Complete || noProgressPage.ErrorCode != "no_progress_page")
            return "no_progress_page";

        var rowLimit = Collect(
            _ => Task.FromResult(Page("0", new SampleRow("A", "A"), new SampleRow("B", "B"))),
            maxRowsPerPage: 1);
        if (rowLimit.Complete || rowLimit.ErrorCode != "page_row_limit_exceeded")
            return "page_row_limit";

        var failedRequest = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(-1, "failed", false, "", Array.Empty<SampleRow>())));
        if (failedRequest.Complete || failedRequest.Status != "ERROR"
            || failedRequest.ErrorCode != "request_failed")
            return "request_return_code";

        var missingCallback = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(0, "synthetic", false, "0", Array.Empty<SampleRow>())));
        if (missingCallback.Complete || missingCallback.ErrorCode != "callback_missing")
            return "callback_missing";

        var malformed = CollectAsync(
            _ => Task.FromResult(Page("0", new SampleRow("", "A"))),
            row => row.Time,
            row => row.Payload,
            row => string.IsNullOrWhiteSpace(row.Time) ? "missing_time" : null,
            100,
            pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (malformed.Complete || malformed.ErrorCode != "malformed_row:missing_time")
            return "malformed_row";

        var pageCount = 0;
        var cap = Collect(_ =>
        {
            var index = pageCount++;
            return Task.FromResult(Page("2", new SampleRow("T" + index, "V" + index)));
        });
        if (cap.Complete || cap.ErrorCode != "maximum_pages_reached"
            || cap.PagesFetched != MaximumPages || pageCount != MaximumPages
            || cap.Continuation != "2")
            return "maximum_pages";

        var reportedOverflow = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(0, "synthetic", true, "0",
                new[] { new SampleRow("A", "A"), new SampleRow("B", "B") },
                ReportedRowCount: 20)), maxRowsPerPage: 10);
        if (reportedOverflow.Complete || reportedOverflow.ErrorCode != "page_row_limit_exceeded"
            || reportedOverflow.RawRowCount != 20)
            return "reported_row_count_overflow";

        // Exact OPT50029 per-page boundary: 900 captured rows may complete.
        var rowsAtOpt50029Ceiling = Enumerable.Range(0, 900)
            .Select(index => new SampleRow("T" + index, "V" + index))
            .ToArray();
        var opt50029AtCeiling = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(0, "synthetic", true, "0",
                rowsAtOpt50029Ceiling, ReportedRowCount: 900)), maxRowsPerPage: 900);
        if (!opt50029AtCeiling.Complete || opt50029AtCeiling.PagesFetched != 1
            || opt50029AtCeiling.RawRowCount != 900 || opt50029AtCeiling.UniqueRowCount != 900)
            return "opt50029_900_row_acceptance";

        // Any report above the OPT50029 per-response cap must fail closed.
        var opt50029PageCeiling = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(0, "synthetic", true, "0",
                new[] { new SampleRow("20261019090500", "synthetic") },
                ReportedRowCount: 901)), maxRowsPerPage: 900);
        if (opt50029PageCeiling.Complete
            || opt50029PageCeiling.ErrorCode != "page_row_limit_exceeded"
            || opt50029PageCeiling.RawRowCount != 901)
            return "opt50029_901_row_rejection";

        return null;
    }

    internal static bool SelfTest() => SelfTestFailure() is null;

    private sealed record SampleRow(string Time, string Payload);
}
