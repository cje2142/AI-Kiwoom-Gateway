namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        AdapterOptions options;
        try
        {
            options = AdapterOptions.Parse(args);
        }
        catch (ArgumentException ex)
        {
            Console.Error.WriteLine(ex.Message);
            return 2;
        }

        if (options.SelfTest)
            return AdapterSelfTest.Run();

        ApplicationConfiguration.Initialize();
        var state = new AdapterStateStore(options);
        var realtime = new FuturesRealtimeEventStore();
        LocalStatusServer? server = null;

        try
        {
            bool isolatedProbe = options.F5HistoryProbe || options.F5RolloverProbe;
            if (!isolatedProbe)
            {
                server = new LocalStatusServer(options, state, realtime);
                try
                {
                    server.Start();
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine($"localhost bridge start failed: {ex.GetType().Name}");
                    return 3;
                }

                state.Update(s => s with { State = "LOCAL_BRIDGE_READY" });
            }
            else
            {
                state.Update(s => s with { State = "F5_PROBE_READY_NO_BRIDGE" });
            }

            Application.Run(new OpenApiHostForm(options, state, realtime));
            return 0;
        }
        finally
        {
            if (server is not null)
                server.DisposeAsync().AsTask().GetAwaiter().GetResult();
        }
    }
}
