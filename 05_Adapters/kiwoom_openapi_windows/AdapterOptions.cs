namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterOptions(
    string BindHost,
    int Port,
    bool LoginRequested,
    bool SelfTest,
    bool F5HistoryProbe,
    string? F5HistoryProbeOutput)
{
    public static AdapterOptions Parse(string[] args)
    {
        string host = "127.0.0.1";
        int port = 18765;
        bool login = false;
        bool selfTest = false;
        bool f5HistoryProbe = false;
        string? f5HistoryProbeOutput = null;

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
                default:
                    throw new ArgumentException($"unsupported argument: {args[i]}");
            }
        }

        if (host != "127.0.0.1" && host != "localhost")
            throw new ArgumentException("v0.1 adapter bind host must remain localhost only");
        if (port is < 1024 or > 65535)
            throw new ArgumentException("--port must be between 1024 and 65535");

        return new AdapterOptions(host, port, login, selfTest, f5HistoryProbe, f5HistoryProbeOutput);
    }

    private static string RequireValue(string[] args, ref int index, string name)
    {
        if (++index >= args.Length)
            throw new ArgumentException($"{name} requires a value");
        return args[index];
    }
}
