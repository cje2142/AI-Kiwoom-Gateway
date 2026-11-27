namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class ResearchHistoryProbeBridge
{
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _hasRun;
    private Func<string, string, string, Task<object>>? _handler;

    internal void Bind(Func<string, string, string, Task<object>> handler)
        => _handler = handler;

    internal async Task<object> RunAsync(
        string timeUnit,
        string timeSearch,
        string chartTimeUnit)
    {
        // One shared OCX/STA session: serialize the full two-TR probe, including pages.
        await _gate.WaitAsync();
        try
        {
            if (_hasRun)
                await Task.Delay(BoundedHistoryPager.MinimumPageDelayMilliseconds);
            _hasRun = true;

            var handler = _handler;
            if (handler is null)
                return new { error = "research_probe_not_ready" };
            return await handler(timeUnit, timeSearch, chartTimeUnit);
        }
        finally
        {
            _gate.Release();
        }
    }
}
