using System.Threading;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class AdapterStateStore
{
    private AdapterStatus _status;
    private long _sequence;

    public AdapterStateStore(AdapterOptions options, string streamEpochId)
    {
        if (!Guid.TryParse(streamEpochId, out var parsedEpochId)
            || parsedEpochId == Guid.Empty)
            throw new ArgumentException("streamEpochId must be a non-empty UUID", nameof(streamEpochId));

        _status = AdapterStatus.Initial(options, parsedEpochId.ToString("D"));
    }

    public AdapterStatus Snapshot() => Volatile.Read(ref _status);

    public long NextSequence() => Interlocked.Increment(ref _sequence);

    public void RecordRawRealtimeCallback(string? realType, string? realKey)
    {
        Update(s => s with
        {
            RawRealtimeCallbackCount = s.RawRealtimeCallbackCount + 1,
            LastRawRealtimeAt = DateTimeOffset.UtcNow,
            LastRawRealtimeType = realType,
            LastRawRealtimeKey = realKey
        });
    }

    public void Update(Func<AdapterStatus, AdapterStatus> updater)
    {
        while (true)
        {
            var current = Snapshot();
            var next = updater(current) with
            {
                AdapterSequence = Volatile.Read(ref _sequence),
                UpdatedAt = DateTimeOffset.UtcNow
            };
            if (ReferenceEquals(
                Interlocked.CompareExchange(ref _status, next, current),
                current))
                return;
        }
    }
}
