namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record FuturesRealtimeEvent(
    string SchemaVersion,
    string EventType,
    string Symbol,
    string RealType,
    long AdapterSequence,
    DateTimeOffset ReceivedAt,
    IReadOnlyDictionary<string, string> Fields,
    string SourceVerification,
    bool ExecutionEnabled);
