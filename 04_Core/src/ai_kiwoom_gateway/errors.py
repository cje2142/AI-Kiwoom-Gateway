"""Gateway exception hierarchy."""

class GatewayError(Exception):
    """Base class for all gateway-specific errors."""


class ConfigError(GatewayError):
    """Configuration is missing or invalid."""


class AuthError(GatewayError):
    """Authentication or token lifecycle failure."""


class TransportError(GatewayError):
    """Base class for transport failures."""


class TransportTimeout(TransportError):
    """Transport request timed out."""


class TransportUnavailable(TransportError):
    """Transport could not reach the provider."""


class ProviderError(GatewayError):
    """Provider returned a logical/API error."""


class RateLimitError(ProviderError):
    """Provider or local policy rate limit was reached."""


class EndpointNotAllowedError(GatewayError):
    """Requested endpoint is not present in the read-only allowlist."""


class StorageError(GatewayError):
    """Local persistence failed."""


class DatabaseOperationError(StorageError):
    """Database operation failed, preserving an optional native exception cause."""


class ReplayError(GatewayError):
    """Replay execution or input validation failed."""


class AmbiguousStorageCommitError(StorageError):
    """NDJSON append succeeded but its catalog commit failed; do not retry."""
