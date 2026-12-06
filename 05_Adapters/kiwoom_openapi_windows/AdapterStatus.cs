namespace AI.Kiwoom.OpenApi.WindowsAdapter;

internal sealed record AdapterStatus(
    string AdapterVersion,
    string? SourceInstallationId,
    string StreamEpochId,
    string? SourceIdentity,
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
    int? SetRealRegReturnCode,
    long RawRealtimeCallbackCount,
    DateTimeOffset? LastRawRealtimeAt,
    string? LastRawRealtimeType,
    string? LastRawRealtimeKey,
    DateTimeOffset? LastRealtimeAt,
    long AdapterSequence,
    DateTimeOffset UpdatedAt,
    string? LastError)
{
    public static AdapterStatus Initial(AdapterOptions options, string streamEpochId) => new(
        AdapterVersion: "0.1.0",
        SourceInstallationId: options.SourceInstallationId,
        StreamEpochId: streamEpochId,
        SourceIdentity: options.SourceInstallationId is null
            ? null
            : $"{options.SourceInstallationId}/{streamEpochId}",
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
        SetRealRegReturnCode: null,
        RawRealtimeCallbackCount: 0,
        LastRawRealtimeAt: null,
        LastRawRealtimeType: null,
        LastRawRealtimeKey: null,
        LastRealtimeAt: null,
        AdapterSequence: 0,
        UpdatedAt: DateTimeOffset.UtcNow,
        LastError: null);
}
