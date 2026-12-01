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
            if (options.StockSymbols.Length != 0)
                return Fail("stock_subscription_must_default_off");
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

            // Exercise the actual C# stock FIFO at its exact capacity boundary.
            // Keep this synthetic and OCX-free; sequence starts at one in this store.
            var boundaryStore = new StockRealtimeEventStore(stockOptions.StockSymbols);
            var boundaryFields = new Dictionary<string, string> { ["10"] = "+20800" };
            for (var i = 0; i < 4097; i++)
            {
                var sequence = boundaryStore.NextSequence();
                boundaryStore.Publish(new StockRealtimeEvent(
                    SchemaVersion: "0.1",
                    EventType: "STOCK_TRADE_RAW",
                    Symbol: "005930",
                    RealType: StockRealtimeSpec.TradeRealType,
                    AdapterSequence: sequence,
                    ReceivedAt: DateTimeOffset.UtcNow,
                    Fields: boundaryFields,
                    SourceVerification: "SYNTHETIC_SELF_TEST",
                    ExecutionEnabled: false));
            }

            var beforeDropBoundary = JsonSerializer.Serialize(boundaryStore.QueryAfter(0, 1));
            if (!beforeDropBoundary.Contains("\"oldest_sequence\":2", StringComparison.Ordinal)
                || !beforeDropBoundary.Contains("\"latest_sequence\":4097", StringComparison.Ordinal)
                || !beforeDropBoundary.Contains("\"event_count\":1", StringComparison.Ordinal)
                || !beforeDropBoundary.Contains("\"overflow_detected\":true", StringComparison.Ordinal))
                return Fail("stock_fifo_capacity_plus_one_oldest_cursor");

            var atDropBoundary = JsonSerializer.Serialize(boundaryStore.QueryAfter(1, 1));
            if (!atDropBoundary.Contains("\"oldest_sequence\":2", StringComparison.Ordinal)
                || !atDropBoundary.Contains("\"latest_sequence\":4097", StringComparison.Ordinal)
                || !atDropBoundary.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("stock_fifo_dropped_through_boundary_cursor");

            var retainedWindow = JsonSerializer.Serialize(boundaryStore.QueryAfter(1, 1000));
            using (var retainedWindowDocument = JsonDocument.Parse(retainedWindow))
            {
                var retainedWindowRoot = retainedWindowDocument.RootElement;
                if (retainedWindowRoot.GetProperty("event_count").GetInt32() != 1000)
                    return Fail("stock_fifo_retained_window_count");
                var firstRetained = retainedWindowRoot.GetProperty("events")[0]
                    .GetProperty("AdapterSequence").GetInt64();
                var retainedItems = retainedWindowRoot.GetProperty("events");
                var lastRetained = retainedItems[retainedItems.GetArrayLength() - 1]
                    .GetProperty("AdapterSequence").GetInt64();
                if (firstRetained != 2 || lastRetained != 1001)
                    return Fail("stock_fifo_retained_window_sequence_range");
            }

            var retainedSequences = new List<long>();
            for (var afterSequence = 1L; afterSequence < 4097; afterSequence += 1000)
            {
                var pageJson = JsonSerializer.Serialize(boundaryStore.QueryAfter(afterSequence, 1000));
                if (pageJson.Contains("\"overflow_detected\":true", StringComparison.Ordinal))
                    return Fail("stock_fifo_retained_page_overflow");
                using var pageDocument = JsonDocument.Parse(pageJson);
                foreach (var item in pageDocument.RootElement.GetProperty("events").EnumerateArray())
                    retainedSequences.Add(item.GetProperty("AdapterSequence").GetInt64());
            }
            if (retainedSequences.Count != 4096
                || retainedSequences[0] != 2
                || retainedSequences[^1] != 4097
                || retainedSequences.Distinct().Count() != 4096)
                return Fail("stock_fifo_all_retained_sequences");

            var exactCapacityStore = new StockRealtimeEventStore(stockOptions.StockSymbols);
            for (var i = 0; i < 4096; i++)
            {
                var sequence = exactCapacityStore.NextSequence();
                exactCapacityStore.Publish(new StockRealtimeEvent(
                    SchemaVersion: "0.1",
                    EventType: "STOCK_TRADE_RAW",
                    Symbol: "005930",
                    RealType: StockRealtimeSpec.TradeRealType,
                    AdapterSequence: sequence,
                    ReceivedAt: DateTimeOffset.UtcNow,
                    Fields: boundaryFields,
                    SourceVerification: "SYNTHETIC_SELF_TEST",
                    ExecutionEnabled: false));
            }

            var exactCapacity = JsonSerializer.Serialize(exactCapacityStore.QueryAfter(0, 1));
            if (!exactCapacity.Contains("\"oldest_sequence\":1", StringComparison.Ordinal)
                || !exactCapacity.Contains("\"latest_sequence\":4096", StringComparison.Ordinal)
                || !exactCapacity.Contains("\"overflow_detected\":false", StringComparison.Ordinal))
                return Fail("stock_fifo_exact_capacity");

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

            var gappedSequenceStore = new FuturesRealtimeEventStore();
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
            Console.WriteLine("realtime_buffer=true");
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
