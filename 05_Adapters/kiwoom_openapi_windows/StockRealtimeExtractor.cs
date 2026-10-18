namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class StockRealtimeExtractor
{
    public static StockRealtimeEvent? Extract(
        string symbol,
        string realType,
        Func<int, string> readFid,
        long sequence)
    {
        var eventType = StockRealtimeSpec.Classify(realType);
        if (eventType == "UNSUPPORTED")
            return null;

        var fids = realType == StockRealtimeSpec.TradeRealType
            ? StockRealtimeSpec.TradeFids
            : StockRealtimeSpec.OrderbookFids;

        var fields = new Dictionary<string, string>(fids.Length);
        foreach (var fid in fids)
            fields[fid.ToString()] = (readFid(fid) ?? string.Empty).Trim();

        return new StockRealtimeEvent(
            SchemaVersion: "0.1",
            EventType: eventType,
            Symbol: symbol.Trim(),
            RealType: realType,
            AdapterSequence: sequence,
            ReceivedAt: DateTimeOffset.UtcNow,
            Fields: fields,
            SourceVerification: "VERIFIED_DIRECT_FID_REGISTRY",
            ExecutionEnabled: false);
    }
}
