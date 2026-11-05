namespace AI.Kiwoom.OpenApi.WindowsAdapter;

// Holds the shared OCX request/input path until the original asynchronous TR
// operation actually settles. Waiting callers have a finite acquisition bound;
// a caller that times out while queued is never allowed to execute later.
internal sealed class ExclusiveAsyncRequestGate
{
    private readonly SemaphoreSlim _gate = new(1, 1);

    internal async Task<T> RunAsync<T>(Func<Task<T>> operation, TimeSpan acquisitionTimeout)
    {
        ArgumentNullException.ThrowIfNull(operation);
        if (acquisitionTimeout <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(acquisitionTimeout));

        if (!await _gate.WaitAsync(acquisitionTimeout))
            throw new TimeoutException("request_gate_timeout");

        try
        {
            return await operation();
        }
        finally
        {
            _gate.Release();
        }
    }

    internal static bool SelfTest()
    {
        var gate = new ExclusiveAsyncRequestGate();
        var entered = new TaskCompletionSource<bool>(
            TaskCreationOptions.RunContinuationsAsynchronously);
        var release = new TaskCompletionSource<int>(
            TaskCreationOptions.RunContinuationsAsynchronously);

        var first = gate.RunAsync(async () =>
        {
            entered.TrySetResult(true);
            return await release.Task;
        }, TimeSpan.FromSeconds(1));

        entered.Task.GetAwaiter().GetResult();

        var secondOperationInvoked = false;
        try
        {
            gate.RunAsync(() =>
            {
                secondOperationInvoked = true;
                return Task.FromResult(2);
            }, TimeSpan.FromMilliseconds(25)).GetAwaiter().GetResult();
            return false;
        }
        catch (TimeoutException)
        {
        }

        if (secondOperationInvoked)
            return false;

        release.TrySetResult(1);
        if (first.GetAwaiter().GetResult() != 1)
            return false;

        var third = gate.RunAsync(
            () => Task.FromResult(3),
            TimeSpan.FromSeconds(1)).GetAwaiter().GetResult();

        return third == 3 && !secondOperationInvoked;
    }
}
