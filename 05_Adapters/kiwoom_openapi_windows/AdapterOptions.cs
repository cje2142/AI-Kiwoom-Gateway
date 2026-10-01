namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterOptions(
    string BindHost,
    int Port,
    bool LoginRequested,
    bool SelfTest,
    bool F5HistoryProbe,
    string? F5HistoryProbeOutput,
    bool F5RolloverProbe,
    string? F5RolloverProbeOutput,
    string? F5RolloverProbeDate,
    string? F5RolloverProbeSymbol)
{
    public static AdapterOptions Parse(string[] args)
    {
        string host = "127.0.0.1";
        int port = 18765;
        bool login = false;
        bool selfTest = false;
        bool f5HistoryProbe = false;
        string? f5HistoryProbeOutput = null;
        bool f5RolloverProbe = false;
        string? f5RolloverProbeOutput = null;
        string? f5RolloverProbeDate = null;
        string? f5RolloverProbeSymbol = null;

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
                case "--f5-history-probe":
                    f5HistoryProbe = true;
                    login = true;
                    break;
                case "--f5-history-probe-output":
                    f5HistoryProbeOutput = RequireValue(args, ref i, "--f5-history-probe-output");
                    break;
                case "--f5-rollover-probe":
                    f5RolloverProbe = true;
                    login = true;
                    break;
                case "--f5-rollover-probe-output":
                    f5RolloverProbeOutput = RequireValue(args, ref i, "--f5-rollover-probe-output");
                    break;
                case "--f5-rollover-probe-date":
                    f5RolloverProbeDate = RequireValue(args, ref i, "--f5-rollover-probe-date");
                    break;
                case "--f5-rollover-probe-symbol":
                    f5RolloverProbeSymbol = RequireValue(args, ref i, "--f5-rollover-probe-symbol");
                    break;
                default:
                    throw new ArgumentException($"unsupported argument: {args[i]}");
            }
        }

        if (host != "127.0.0.1" && host != "localhost")
            throw new ArgumentException("v0.1 adapter bind host must remain localhost only");
        if (port is < 1024 or > 65535)
            throw new ArgumentException("--port must be between 1024 and 65535");
        if (f5RolloverProbeDate is not null &&
            (f5RolloverProbeDate.Length != 8 || !f5RolloverProbeDate.All(char.IsDigit)))
            throw new ArgumentException("--f5-rollover-probe-date must be YYYYMMDD");

        return new AdapterOptions(
            host,
            port,
            login,
            selfTest,
            f5HistoryProbe,
            f5HistoryProbeOutput,
            f5RolloverProbe,
            f5RolloverProbeOutput,
            f5RolloverProbeDate,
            f5RolloverProbeSymbol);
    }

    private static string RequireValue(string[] args, ref int index, string name)
    {
        if (++index >= args.Length)
            throw new ArgumentException($"{name} requires a value");
        return args[index];
    }
}
