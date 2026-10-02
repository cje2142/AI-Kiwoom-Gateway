namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class ResearchHistoryProbeBridge
{
    private Func<string, string, Task<object>>? _handler;

    internal void Bind(Func<string, string, Task<object>> handler)
        => _handler = handler;

    internal async Task<object> RunAsync(string timeUnit, string timeSearch)
    {
        var handler = _handler;
        if (handler is null)
            return new { error = "research_probe_not_ready" };
        return await handler(timeUnit, timeSearch);
    }
}
