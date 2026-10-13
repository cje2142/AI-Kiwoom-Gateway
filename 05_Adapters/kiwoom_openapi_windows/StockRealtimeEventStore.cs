namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class StockRealtimeEventStore
{
    private const int Capacity = 4096;
    private readonly object _gate = new();
    private readonly Queue<StockRealtimeEvent> _events = new();
    private readonly string[] _symbols;
    private long _sequence;
    private StockRealtimeEvent? _trade;
    private StockRealtimeEvent? _orderbook;
    private long _droppedThroughSequence;
    private bool _registered;
    private int? _setRealRegReturnCode;

    public StockRealtimeEventStore(IEnumerable<string> symbols)
    {
        _symbols = symbols.Distinct(StringComparer.Ordinal).ToArray();
    }

    public IReadOnlyList<string> Symbols => _symbols;
    public long NextSequence() => Interlocked.Increment(ref _sequence);

    public void SetRegistrationResult(int returnCode)
    {
        lock (_gate)
        {
            _setRealRegReturnCode = returnCode;
            _registered = returnCode == 0 && _symbols.Length > 0;
        }
    }

    public object Status()
    {
        lock (_gate)
        {
            return new
            {
                enabled = _symbols.Length > 0,
                registered = _registered,
                set_real_reg_return_code = _setRealRegReturnCode,
                symbols = _symbols,
                execution_enabled = false,
                event_count = _events.Count,
                latest_sequence = _events.Count == 0 ? (long?)null : _events.Last().AdapterSequence,
                dropped_through_sequence = _droppedThroughSequence
            };
        }
    }

    public void Publish(StockRealtimeEvent value)
    {
        if (value.EventType == "STOCK_TRADE_RAW")
            Volatile.Write(ref _trade, value);
        else if (value.EventType == "STOCK_ORDERBOOK_RAW")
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
            var values = _events
                .Where(x => x.AdapterSequence > afterSequence)
                .Take(limit)
                .ToArray();
            var latest = _events.Count == 0 ? (long?)null : _events.Last().AdapterSequence;
            return new
            {
                after_sequence = afterSequence,
                oldest_sequence = _events.Count == 0 ? (long?)null : _events.Peek().AdapterSequence,
                latest_sequence = latest,
                overflow_detected = afterSequence < _droppedThroughSequence,
                event_count = values.Length,
                events = values
            };
        }
    }
}
