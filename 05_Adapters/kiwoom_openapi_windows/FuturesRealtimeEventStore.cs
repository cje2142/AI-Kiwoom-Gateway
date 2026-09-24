using System.Threading;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed class FuturesRealtimeEventStore
{
    private FuturesRealtimeEvent? _trade;
    private FuturesRealtimeEvent? _orderbook;

    public void Publish(FuturesRealtimeEvent value)
    {
        if (value.EventType == "FUTURES_TRADE_RAW")
            Volatile.Write(ref _trade, value);
        else if (value.EventType == "FUTURES_ORDERBOOK_RAW")
            Volatile.Write(ref _orderbook, value);
    }

    public object Snapshot() => new
    {
        trade = Volatile.Read(ref _trade),
        orderbook = Volatile.Read(ref _orderbook)
    };
}
