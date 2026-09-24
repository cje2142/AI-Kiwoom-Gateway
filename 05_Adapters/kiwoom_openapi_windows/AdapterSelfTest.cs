using System.Text.Json;

namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal static class AdapterSelfTest
{
    public static int Run()
    {
        try
        {
            var options = AdapterOptions.Parse(new[]
            {
                "--bind", "127.0.0.1",
                "--port", "18765",
                "--self-test"
            });
            if (options.BindHost != "127.0.0.1" || options.Port != 18765)
                return Fail("option_parse");
            if (options.LoginRequested)
                return Fail("unexpected_login");

            var state = new AdapterStateStore(options);
            var status = state.Snapshot();
            if (status.ExecutionEnabled)
                return Fail("execution_must_be_disabled");
            if (status.BindHost != "127.0.0.1")
                return Fail("localhost_boundary");

            var envelope = AdapterEnvelope.Create(
                "ADAPTER_SELF_TEST",
                state.NextSequence(),
                new { execution = false });
            var json = JsonSerializer.Serialize(envelope);
            if (!json.Contains("KIWOOM_OPENAPI_PLUS", StringComparison.Ordinal))
                return Fail("envelope_source");
            if (!json.Contains("LOCALHOST_HTTP", StringComparison.Ordinal))
                return Fail("envelope_transport");

            try
            {
                AdapterOptions.Parse(new[] { "--bind", "0.0.0.0" });
                return Fail("non_local_bind_accepted");
            }
            catch (ArgumentException)
            {
            }

            Console.WriteLine("OPENAPI_ADAPTER_SELF_TEST_PASS");
            Console.WriteLine("execution_enabled=false");
            Console.WriteLine("localhost_only=true");
            Console.WriteLine("ocx_instantiated=false");
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"OPENAPI_ADAPTER_SELF_TEST_FAIL:{ex.GetType().Name}");
            return 2;
        }
    }

    private static int Fail(string code)
    {
        Console.Error.WriteLine($"OPENAPI_ADAPTER_SELF_TEST_FAIL:{code}");
        return 2;
    }
}
