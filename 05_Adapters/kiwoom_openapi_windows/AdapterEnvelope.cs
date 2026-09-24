namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterEnvelope(
    string SchemaVersion,
    string EventType,
    long AdapterSequence,
    DateTimeOffset ReceivedAt,
    string SourceChannel,
    string Transport,
    object Payload)
{
    public static AdapterEnvelope Create(
        string eventType,
        long sequence,
        object payload) => new(
            SchemaVersion: "0.1",
            EventType: eventType,
            AdapterSequence: sequence,
            ReceivedAt: DateTimeOffset.UtcNow,
            SourceChannel: "KIWOOM_OPENAPI_PLUS",
            Transport: "LOCALHOST_HTTP",
            Payload: payload);
}
