namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class StockRealtimeSpec
{
    public const string TradeRealType = "주식체결";
    public const string OrderbookRealType = "주식호가잔량";
    public const string ScreenNo = "9201";

    // FIDs are sourced from the Gateway's endpoint-specific native field map.
    public static readonly int[] TradeFids =
    {
        20, 10, 11, 12, 15, 13, 14, 16, 17, 18, 25, 27, 28,
        228, 290, 1030, 1031, 1314, 1315, 1316, 9081
    };

    public static readonly int[] OrderbookFids =
        new[] { 21 }
            .Concat(Enumerable.Range(41, 10))
            .Concat(Enumerable.Range(51, 10))
            .Concat(Enumerable.Range(61, 10))
            .Concat(Enumerable.Range(71, 10))
            .Concat(Enumerable.Range(81, 10))
            .Concat(Enumerable.Range(91, 10))
            .Concat(new[] { 121, 122, 125, 126, 23, 24, 13, 128, 129, 138, 139 })
            .ToArray();

    public static readonly string AllFidsCsv = string.Join(
        ";",
        TradeFids.Concat(OrderbookFids).Distinct().OrderBy(x => x));

    public static string Classify(string realType) => realType switch
    {
        TradeRealType => "STOCK_TRADE_RAW",
        OrderbookRealType => "STOCK_ORDERBOOK_RAW",
        _ => "UNSUPPORTED"
    };
}
