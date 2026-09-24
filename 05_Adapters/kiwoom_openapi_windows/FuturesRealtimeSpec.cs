namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class FuturesRealtimeSpec
{
    public const string TradeRealType = "선물시세";
    public const string OrderbookRealType = "선물호가잔량";
    public const string ScreenNo = "9101";

    public static readonly int[] TradeFids =
    {
        20, 10, 11, 12, 27, 28, 15, 13, 14, 16, 17, 18,
        195, 181, 196, 182, 183, 184, 186, 197, 246, 247, 248
    };

    public static readonly int[] OrderbookFids =
    {
        21, 27, 28,
        41, 42, 43, 44, 45,
        51, 52, 53, 54, 55,
        61, 62, 63, 64, 65,
        71, 72, 73, 74, 75,
        81, 82, 83, 84, 85,
        91, 92, 93, 94, 95,
        101, 102, 103, 104, 105,
        111, 112, 113, 114, 115,
        121, 122, 125, 126, 128, 137, 13, 23, 292
    };

    public static readonly string AllFidsCsv = string.Join(
        ";",
        TradeFids.Concat(OrderbookFids).Distinct().OrderBy(x => x));

    public static string Classify(string realType) => realType switch
    {
        TradeRealType => "FUTURES_TRADE_RAW",
        OrderbookRealType => "FUTURES_ORDERBOOK_RAW",
        _ => "UNSUPPORTED"
    };
}
