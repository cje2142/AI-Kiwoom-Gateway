using System.Threading;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class FuturesRealtimeEventStore
{
    private const int Capacity = 4096;
    private readonly string? _sourceIdentity;
    private readonly object _gate = new();
    private readonly Queue<FuturesRealtimeEvent> _events = new();
    private FuturesRealtimeEvent? _trade;
    private FuturesRealtimeEvent? _orderbook;
    private long _droppedThroughSequence;

    public FuturesRealtimeEventStore(string? sourceIdentity = null)
    {
        _sourceIdentity = sourceIdentity;
    }

    public void Publish(FuturesRealtimeEvent value)
    {
        if (!string.Equals(value.SourceIdentity, _sourceIdentity, StringComparison.Ordinal))
            throw new InvalidOperationException("Futures event source identity does not match this Adapter stream epoch");

        if (value.EventType == "FUTURES_TRADE_RAW")
            Volatile.Write(ref _trade, value);
        else if (value.EventType == "FUTURES_ORDERBOOK_RAW")
            Volatile.Write(ref _orderbook, value);

        lock (_gate)
        {
            _events.Enqueue(value);
            while (_events.Count > Capacity)
            {
                var dropped = _events.Dequeue();
                _droppedThroughSequence = Math.Max(_droppedThroughSequence, dropped.AdapterSequence);
            }
        }
    }

    public object Snapshot() => new
    {
        trade = Volatile.Read(ref _trade),
        orderbook = Volatile.Read(ref _orderbook)
    };

    public object QueryAfter(long afterSequence, int limit)
    {
        if (limit is < 1 or > 1000)
            throw new ArgumentOutOfRangeException(nameof(limit));

        lock (_gate)
        {
            long? oldest = _events.Count == 0 ? null : _events.Peek().AdapterSequence;
            long? latest = _events.Count == 0 ? null : _events.Last().AdapterSequence;
            bool overflow = afterSequence < _droppedThroughSequence;

            var values = _events
                .Where(x => x.AdapterSequence > afterSequence)
                .Take(limit)
                .ToArray();

            return new
            {
                source_identity = _sourceIdentity,
                after_sequence = afterSequence,
                oldest_sequence = oldest,
                latest_sequence = latest,
                overflow_detected = overflow,
                event_count = values.Length,
                events = values
            };
        }
    }
}
