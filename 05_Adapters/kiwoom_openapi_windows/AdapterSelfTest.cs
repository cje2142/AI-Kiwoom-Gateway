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
                "--self-test",
                "--source-installation-id", "00000000-0000-4000-8000-000000000001"
            });
            if (options.BindHost != "127.0.0.1" || options.Port != 18765)
                return Fail("option_parse");
            if (options.LoginRequested)
                return Fail("unexpected_login");
            if (options.StockSymbols.Length != 0)
                return Fail("stock_subscription_must_default_off");
            if (Thread.CurrentThread.GetApartmentState() != ApartmentState.STA)
                return Fail("entrypoint_sta");

            var state = new AdapterStateStore(
                options,
                "00000000-0000-4000-8000-000000000002");
            var status = state.Snapshot();
            if (status.SourceInstallationId != "00000000-0000-4000-8000-000000000001"
                || status.StreamEpochId != "00000000-0000-4000-8000-000000000002"
                || status.SourceIdentity != "00000000-0000-4000-8000-000000000001/00000000-0000-4000-8000-000000000002")
                return Fail("source_identity_epoch_contract");

            try
            {
                AdapterOptions.Parse(new[] { "--source-installation-id", "not-a-uuid" });
                return Fail("invalid_source_installation_id_accepted");
            }
            catch (ArgumentException)
            {
            }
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

            var stockOptions = AdapterOptions.Parse(new[]
            {
                "--self-test",
                "--stock-symbols", "005930,000660"
            });
            if (stockOptions.StockSymbols.Length != 2
                || stockOptions.StockSymbols[0] != "005930"
                || stockOptions.StockSymbols[1] != "000660")
                return Fail("stock_symbol_opt_in_parse");
            try
            {
                AdapterOptions.Parse(new[] { "--stock-symbols", "005930,INVALID" });
                return Fail("invalid_stock_symbol_accepted");
            }
            catch (ArgumentException)
            {
            }

            if (!StockRealtimeSpec.TradeFids.Contains(20)
                || !StockRealtimeSpec.TradeFids.Contains(15)
                || !StockRealtimeSpec.OrderbookFids.Contains(41)
                || !StockRealtimeSpec.OrderbookFids.Contains(139))
                return Fail("stock_fid_registry");

            var stockFields = new Dictionary<int, string>
            {
                [20] = "100001",
                [10] = "+20800",
                [15] = "+3"
            };
            var stockStore = new StockRealtimeEventStore(stockOptions.StockSymbols);
            var stockTrade = StockRealtimeExtractor.Extract(
                "005930",
                StockRealtimeSpec.TradeRealType,
                fid => stockFields.TryGetValue(fid, out var value) ? value : "",
                stockStore.NextSequence());
            if (stockTrade is null
                || stockTrade.EventType != "STOCK_TRADE_RAW"
                || stockTrade.Fields["10"] != "+20800"
                || stockTrade.ExecutionEnabled)
                return Fail("stock_trade_extractor");

            stockStore.Publish(stockTrade);
            var stockBook = StockRealtimeExtractor.Extract(
                "005930",
                StockRealtimeSpec.OrderbookRealType,
                fid => fid == 21 ? "100002" : "",
                stockStore.NextSequence());
            if (stockBook is null || stockBook.EventType != "STOCK_ORDERBOOK_RAW")
                return Fail("stock_orderbook_extractor");
            stockStore.Publish(stockBook);
            var stockQuery = JsonSerializer.Serialize(stockStore.QueryAfter(0, 10));
            if (!stockQuery.Contains("\"event_count\":2", StringComparison.Ordinal)
                || !stockQuery.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("stock_buffer_query");
            var stockStatus = JsonSerializer.Serialize(stockStore.Status());
            if (!stockStatus.Contains("\"enabled\":true", StringComparison.Ordinal)
                || !stockStatus.Contains("\"registered\":false", StringComparison.Ordinal)
                || !stockStatus.Contains("\"execution_enabled\":false", StringComparison.Ordinal))
                return Fail("stock_subscription_status");

            var fakeFields = new Dictionary<int, string>
            {
                [20] = "100001",
                [15] = "+3",
                [195] = "12345"
            };
            var beforeUnsupportedCallback = state.Snapshot().AdapterSequence;
            var unsupportedEvent = FuturesRealtimeExtractor.Extract(
                "A016C000",
                "UNSUPPORTED_REAL_TYPE",
                _ => "",
                state.NextSequence,
                state.Snapshot().SourceIdentity);
            if (unsupportedEvent is not null
                || state.Snapshot().AdapterSequence != beforeUnsupportedCallback)
                return Fail("unsupported_futures_callback_consumed_sequence");

            var rawTrade = FuturesRealtimeExtractor.Extract(
                "A016C000",
                FuturesRealtimeSpec.TradeRealType,
                fid => fakeFields.TryGetValue(fid, out var value) ? value : "",
                state.NextSequence,
                state.Snapshot().SourceIdentity);
            if (rawTrade is null
                || rawTrade.EventType != "FUTURES_TRADE_RAW"
                || rawTrade.Fields["15"] != "+3"
                || rawTrade.ExecutionEnabled)
                return Fail("futures_trade_extractor");

            var realtimeStore = new FuturesRealtimeEventStore(state.Snapshot().SourceIdentity);
            realtimeStore.Publish(rawTrade);
            try
            {
                realtimeStore.Publish(rawTrade with { SourceIdentity = "different-install/different-epoch" });
                return Fail("foreign_stream_event_accepted");
            }
            catch (InvalidOperationException)
            {
            }
            var rawTrade2 = rawTrade with { AdapterSequence = state.NextSequence() };
            realtimeStore.Publish(rawTrade2);
            var queryJson = JsonSerializer.Serialize(realtimeStore.QueryAfter(0, 10));
            if (!queryJson.Contains("\"source_identity\":\"00000000-0000-4000-8000-000000000001/00000000-0000-4000-8000-000000000002\"", StringComparison.Ordinal))
                return Fail("realtime_source_identity_envelope");
            if (!queryJson.Contains("\"event_count\":2", StringComparison.Ordinal)
                || !queryJson.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("realtime_buffer_query");

            var gappedSequenceStore = new FuturesRealtimeEventStore(state.Snapshot().SourceIdentity);
            gappedSequenceStore.Publish(rawTrade with { AdapterSequence = 100 });
            gappedSequenceStore.Publish(rawTrade with { AdapterSequence = 103 });
            var gappedSequenceJson = JsonSerializer.Serialize(gappedSequenceStore.QueryAfter(50, 10));
            if (!gappedSequenceJson.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("futures_sequence_gap_is_not_overflow");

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
            Console.WriteLine("unsupported_futures_does_not_consume_sequence=true");
            Console.WriteLine("realtime_buffer=true");
            Console.WriteLine("source_identity_epoch=true");
            Console.WriteLine("stock_fid_registry=true");
            Console.WriteLine("stock_realtime_opt_in=true");
            Console.WriteLine("stock_event_buffer=true");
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
