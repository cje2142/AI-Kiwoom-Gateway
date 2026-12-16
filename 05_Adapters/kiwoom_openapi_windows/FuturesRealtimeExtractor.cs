namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class FuturesRealtimeExtractor
{
    public static FuturesRealtimeEvent? Extract(
        string symbol,
        string realType,
        Func<int, string> readFid,
        Func<long> nextSequence,
        string? sourceIdentity)
    {
        var eventType = FuturesRealtimeSpec.Classify(realType);
        if (eventType == "UNSUPPORTED")
            return null;

        var sequence = nextSequence();

        var fids = realType == FuturesRealtimeSpec.TradeRealType
            ? FuturesRealtimeSpec.TradeFids
            : FuturesRealtimeSpec.OrderbookFids;

        var fields = new Dictionary<string, string>(fids.Length);
        foreach (var fid in fids)
        {
            fields[fid.ToString()] = (readFid(fid) ?? string.Empty).Trim();
        }

        return new FuturesRealtimeEvent(
            SchemaVersion: "0.1",
            SourceIdentity: sourceIdentity,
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
