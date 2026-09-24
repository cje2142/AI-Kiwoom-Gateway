namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterStatus(
    string AdapterVersion,
    string State,
    bool OcxCreated,
    bool Connected,
    bool ExecutionEnabled,
    string BindHost,
    int Port,
    string? ServerType,
    string? FrontFutureCode,
    string? FrontFutureName,
    bool RealtimeRegistered,
    DateTimeOffset? LastRealtimeAt,
    long AdapterSequence,
    DateTimeOffset UpdatedAt,
    string? LastError)
{
    public static AdapterStatus Initial(AdapterOptions options) => new(
        AdapterVersion: "0.1.0",
        State: "STARTING",
        OcxCreated: false,
        Connected: false,
        ExecutionEnabled: false,
        BindHost: options.BindHost,
        Port: options.Port,
        ServerType: null,
        FrontFutureCode: null,
        FrontFutureName: null,
        RealtimeRegistered: false,
        LastRealtimeAt: null,
        AdapterSequence: 0,
        UpdatedAt: DateTimeOffset.UtcNow,
        LastError: null);
}
