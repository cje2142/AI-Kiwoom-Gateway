"""Normalizer implementations."""

from ai_kiwoom_gateway.normalizer.ka10063 import (
    NORMALIZER_VERSION as KA10063_NORMALIZER_VERSION,
    NormalizationError as Ka10063NormalizationError,
    normalize_ka10063_capture,
)
from ai_kiwoom_gateway.normalizer.ka90005 import (
    NORMALIZER_VERSION as KA90005_NORMALIZER_VERSION,
    NormalizationError as Ka90005NormalizationError,
    normalize_ka90005_capture,
)

# Backward-compatible alias for the previously exported ka90005 error.
NormalizationError = Ka90005NormalizationError

__all__ = [
    "KA10063_NORMALIZER_VERSION",
    "KA90005_NORMALIZER_VERSION",
    "Ka10063NormalizationError",
    "Ka90005NormalizationError",
    "NormalizationError",
    "normalize_ka10063_capture",
    "normalize_ka90005_capture",
]
