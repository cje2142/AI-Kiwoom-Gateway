namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record HistoryRequestPage<T>(
    int RequestReturnCode,
    string? RequestMessage,
    bool CallbackReceived,
    string Continuation,
    IReadOnlyList<T> Rows,
    string? PageError = null);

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
    // Safety bounds, not Kiwoom vendor limits. A cap hit is always fail-closed.
    internal const int MaximumPages = 10;
    internal const int MaximumTotalRows = 10000;
    internal const int MinimumPageDelayMilliseconds = 1000;

    internal static async Task<HistoryPageCollection<T>> CollectAsync<T>(
        Func<int, Task<HistoryRequestPage<T>>> requestPage,
        Func<T, string> identity,
        Func<T, string> fingerprint,
        Func<T, string?> validateRow,
        int maxRowsPerPage,
        int pageDelayMilliseconds = MinimumPageDelayMilliseconds)
    {
        ArgumentNullException.ThrowIfNull(requestPage);
        ArgumentNullException.ThrowIfNull(identity);
        ArgumentNullException.ThrowIfNull(fingerprint);
        ArgumentNullException.ThrowIfNull(validateRow);
        if (maxRowsPerPage < 0)
            throw new ArgumentOutOfRangeException(nameof(maxRowsPerPage));
        if (pageDelayMilliseconds < 0)
            throw new ArgumentOutOfRangeException(nameof(pageDelayMilliseconds));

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
                page = await requestPage(prevNext);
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
            rawRowCount += page.Rows.Count;

            if (requestReturnCode != 0)
                return Fail("ERROR", "request_failed");
            if (!page.CallbackReceived)
                return Fail("ERROR", "callback_missing");
            if (!string.IsNullOrWhiteSpace(page.PageError))
                return Fail("INCOMPLETE", page.PageError!);
            if (page.Rows.Count > maxRowsPerPage)
                return Fail("INCOMPLETE", "page_row_limit_exceeded");
            if (rawRowCount > MaximumTotalRows)
                return Fail("INCOMPLETE", "total_row_limit_exceeded");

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

            if (page.Rows.Count > 0 && addedThisPage == 0)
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

    // Deterministic synthetic checks use the exact same pager as the OCX paths.
    // No OCX is constructed and no network/API request is made by this method.
    internal static bool SelfTest()
    {
        static HistoryRequestPage<SampleRow> Page(
            string continuation,
            params SampleRow[] rows) =>
            new(0, "synthetic", true, continuation, rows);

        static HistoryPageCollection<SampleRow> Collect(
            Func<int, Task<HistoryRequestPage<SampleRow>>> fetch,
            int maxRowsPerPage = 100) =>
            CollectAsync(
                fetch,
                row => row.Time,
                row => row.Payload,
                _ => null,
                maxRowsPerPage,
                pageDelayMilliseconds: 0).GetAwaiter().GetResult();

        var calls = new List<int>();
        var merged = Collect(prev =>
        {
            calls.Add(prev);
            return Task.FromResult(prev == 0
                ? Page("2", new SampleRow("090500", "A"), new SampleRow("090600", "B"))
                : Page("0", new SampleRow("090600", "B"), new SampleRow("090700", "C")));
        });
        if (!merged.Complete || merged.PagesFetched != 2 || merged.RawRowCount != 4
            || merged.UniqueRowCount != 3 || merged.DuplicateRowCount != 1
            || merged.ConflictingDuplicateCount != 0
            || calls.Count != 2 || calls[0] != 0 || calls[1] != 2
            || merged.Rows.Count != 3)
            return false;

        var timeout = Collect(_ => throw new TimeoutException());
        if (timeout.Complete || timeout.Status != "ERROR" || timeout.ErrorCode != "request_timeout")
            return false;

        var requestException = Collect(_ => throw new InvalidOperationException("synthetic"));
        if (requestException.Complete || requestException.Status != "ERROR"
            || requestException.ErrorCode != "request_exception:InvalidOperationException")
            return false;

        var conflict = Collect(prev => Task.FromResult(prev == 0
            ? Page("2", new SampleRow("090500", "A"))
            : Page("0", new SampleRow("090500", "DIFFERENT"))));
        if (conflict.Complete || conflict.ErrorCode != "conflicting_duplicate_identity"
            || conflict.ConflictingDuplicateCount != 1 || conflict.Rows.Count != 0)
            return false;

        var unknown = Collect(_ => Task.FromResult(Page("1", new SampleRow("A", "A"))));
        if (unknown.Complete || unknown.ErrorCode != "unknown_continuation_token")
            return false;

        var emptyNonTerminal = Collect(_ => Task.FromResult(Page("2")));
        if (emptyNonTerminal.Complete || emptyNonTerminal.ErrorCode != "empty_non_terminal_page")
            return false;

        var emptyTerminal = Collect(_ => Task.FromResult(Page("0")));
        if (!emptyTerminal.Complete || emptyTerminal.UniqueRowCount != 0)
            return false;

        var noProgress = Collect(prev => Task.FromResult(prev == 0
            ? Page("2", new SampleRow("A", "A"))
            : Page("0", new SampleRow("A", "A"))));
        if (noProgress.Complete || noProgress.ErrorCode != "no_progress_page")
            return false;

        var rowLimit = Collect(
            _ => Task.FromResult(Page("0", new SampleRow("A", "A"), new SampleRow("B", "B"))),
            maxRowsPerPage: 1);
        if (rowLimit.Complete || rowLimit.ErrorCode != "page_row_limit_exceeded")
            return false;

        var failedRequest = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(-1, "failed", false, "", Array.Empty<SampleRow>())));
        if (failedRequest.Complete || failedRequest.Status != "ERROR"
            || failedRequest.ErrorCode != "request_failed")
            return false;

        var missingCallback = Collect(_ => Task.FromResult(
            new HistoryRequestPage<SampleRow>(0, "synthetic", false, "0", Array.Empty<SampleRow>())));
        if (missingCallback.Complete || missingCallback.ErrorCode != "callback_missing")
            return false;

        var malformed = Collect(_ => Task.FromResult(Page("0", new SampleRow("", "A"))));
        var malformedResult = CollectAsync(
            _ => Task.FromResult(Page("0", new SampleRow("", "A"))),
            row => row.Time,
            row => row.Payload,
            row => string.IsNullOrWhiteSpace(row.Time) ? "missing_time" : null,
            100,
            pageDelayMilliseconds: 0).GetAwaiter().GetResult();
        if (malformed.Complete || malformed.ErrorCode != "empty_row_identity_or_fingerprint"
            || malformedResult.Complete || malformedResult.ErrorCode != "malformed_row:missing_time")
            return false;

        var pageCount = 0;
        var cap = Collect(_ =>
        {
            var index = pageCount++;
            return Task.FromResult(Page("2", new SampleRow("T" + index, "V" + index)));
        });
        if (cap.Complete || cap.ErrorCode != "maximum_pages_reached"
            || cap.PagesFetched != MaximumPages || pageCount != MaximumPages
            || cap.Continuation != "2")
            return false;

        return true;
    }

    private sealed record SampleRow(string Time, string Payload);
}
