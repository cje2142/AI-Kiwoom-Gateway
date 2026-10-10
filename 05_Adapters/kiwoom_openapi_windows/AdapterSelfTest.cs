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
            if (Thread.CurrentThread.GetApartmentState() != ApartmentState.STA)
                return Fail("entrypoint_sta");

            var state = new AdapterStateStore(options);
            var status = state.Snapshot();
            if (status.ExecutionEnabled)
                return Fail("execution_must_be_disabled");
            if (status.BindHost != "127.0.0.1")
                return Fail("localhost_boundary");
            if (status.SetRealRegReturnCode != null
                || status.RawRealtimeCallbackCount != 0
                || status.LastRawRealtimeAt != null
                || status.LastRawRealtimeType != null
                || status.LastRawRealtimeKey != null)
                return Fail("realtime_diagnostics_initial_state");

            state.NextSequence();
            state.RecordRawRealtimeCallback("SYNTHETIC_UNSUPPORTED_TYPE", "SYNTHETIC_KEY");

            var diagnosticStatus = state.Snapshot();
            if (diagnosticStatus.RawRealtimeCallbackCount != 1
                || diagnosticStatus.LastRawRealtimeAt is null
                || diagnosticStatus.LastRawRealtimeType != "SYNTHETIC_UNSUPPORTED_TYPE"
                || diagnosticStatus.LastRawRealtimeKey != "SYNTHETIC_KEY"
                || diagnosticStatus.LastRealtimeAt != null
                || diagnosticStatus.AdapterSequence != 1)
                return Fail("realtime_diagnostics_callback");

            var diagnosticJson = JsonSerializer.Serialize(diagnosticStatus);
            if (!diagnosticJson.Contains("\"RawRealtimeCallbackCount\":1", StringComparison.Ordinal)
                || !diagnosticJson.Contains("\"LastRawRealtimeType\":\"SYNTHETIC_UNSUPPORTED_TYPE\"", StringComparison.Ordinal)
                || !diagnosticJson.Contains("\"LastRawRealtimeKey\":\"SYNTHETIC_KEY\"", StringComparison.Ordinal))
                return Fail("realtime_diagnostics_json");

            if (!FuturesRealtimeSpec.TradeFids.Contains(15)
                || !FuturesRealtimeSpec.TradeFids.Contains(195)
                || !FuturesRealtimeSpec.OrderbookFids.Contains(41)
                || !FuturesRealtimeSpec.OrderbookFids.Contains(125))
                return Fail("futures_fid_registry");

            var fakeFields = new Dictionary<int, string>
            {
                [20] = "100001",
                [15] = "+3",
                [195] = "12345"
            };
            var rawTrade = FuturesRealtimeExtractor.Extract(
                "A016C000",
                FuturesRealtimeSpec.TradeRealType,
                fid => fakeFields.TryGetValue(fid, out var value) ? value : "",
                state.NextSequence());
            if (rawTrade is null
                || rawTrade.EventType != "FUTURES_TRADE_RAW"
                || rawTrade.Fields["15"] != "+3"
                || rawTrade.ExecutionEnabled)
                return Fail("futures_trade_extractor");

            var realtimeStore = new FuturesRealtimeEventStore();
            realtimeStore.Publish(rawTrade);
            var rawTrade2 = rawTrade with { AdapterSequence = state.NextSequence() };
            realtimeStore.Publish(rawTrade2);
            var queryJson = JsonSerializer.Serialize(realtimeStore.QueryAfter(0, 10));
            if (!queryJson.Contains("\"event_count\":2", StringComparison.Ordinal)
                || !queryJson.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("realtime_buffer_query");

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
            Console.WriteLine("entrypoint_sta=true");
            Console.WriteLine("ocx_instantiated=false");
            Console.WriteLine("futures_fid_registry=true");
            Console.WriteLine("realtime_extractor=true");
            Console.WriteLine("realtime_buffer=true");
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
