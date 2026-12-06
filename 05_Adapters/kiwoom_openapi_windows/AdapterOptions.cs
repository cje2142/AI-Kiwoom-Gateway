namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterOptions(
    string BindHost,
    int Port,
    bool LoginRequested,
    bool SelfTest)
{
    public bool ResearchHistoryProbe { get; init; } = false;
    public string[] StockSymbols { get; init; } = Array.Empty<string>();
    public string? SourceInstallationId { get; init; } = null;

    public static AdapterOptions Parse(string[] args)
    {
        string host = "127.0.0.1";
        int port = 18765;
        bool login = false;
        bool selfTest = false;
        bool researchHistoryProbe = false;
        string[] stockSymbols = Array.Empty<string>();
        string? sourceInstallationId = null;

        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--bind":
                    host = RequireValue(args, ref i, "--bind");
                    break;
                case "--port":
                    if (!int.TryParse(RequireValue(args, ref i, "--port"), out port))
                        throw new ArgumentException("--port must be an integer");
                    break;
                case "--login":
                    login = true;
                    break;
                case "--self-test":
                    selfTest = true;
                    break;
                case "--research-history-probe":
                    researchHistoryProbe = true;
                    break;
                case "--stock-symbols":
                    stockSymbols = ParseStockSymbols(RequireValue(args, ref i, "--stock-symbols"));
                    break;
                case "--source-installation-id":
                {
                    var rawInstallationId = RequireValue(args, ref i, "--source-installation-id");
                    if (!Guid.TryParse(rawInstallationId, out var parsedInstallationId)
                        || parsedInstallationId == Guid.Empty)
                        throw new ArgumentException("--source-installation-id must be a non-empty UUID");
                    sourceInstallationId = parsedInstallationId.ToString("D");
                    break;
                }
                default:
                    throw new ArgumentException($"unsupported argument: {args[i]}");
            }
        }

        if (host != "127.0.0.1" && host != "localhost")
            throw new ArgumentException("v0.1 adapter bind host must remain localhost only");
        if (port is < 1024 or > 65535)
            throw new ArgumentException("--port must be between 1024 and 65535");

        return new AdapterOptions(host, port, login, selfTest)
        {
            ResearchHistoryProbe = researchHistoryProbe,
            StockSymbols = stockSymbols,
            SourceInstallationId = sourceInstallationId
        };
    }

    private static string[] ParseStockSymbols(string raw)
    {
        var symbols = raw.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
        if (symbols.Length is < 1 or > 100)
            throw new ArgumentException("--stock-symbols requires 1 to 100 comma-separated six-digit symbols");
        if (symbols.Any(symbol => symbol.Length != 6 || !symbol.All(char.IsDigit)))
            throw new ArgumentException("--stock-symbols accepts only six-digit numeric stock codes");
        if (symbols.Distinct(StringComparer.Ordinal).Count() != symbols.Length)
            throw new ArgumentException("--stock-symbols must not contain duplicates");
        return symbols;
    }

    private static string RequireValue(string[] args, ref int index, string name)
    {
        if (++index >= args.Length)
            throw new ArgumentException($"{name} requires a value");
        return args[index];
    }
}
