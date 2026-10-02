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
        var research = new ResearchHistoryProbeBridge();
        var server = new LocalStatusServer(options, state, realtime, research);

        try
        {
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
            Application.Run(new OpenApiHostForm(options, state, realtime, research));
            return 0;
        }
        finally
        {
            server.DisposeAsync().AsTask().GetAwaiter().GetResult();
        }
    }
}
