"""Data Quality evaluation implementations."""

from ai_kiwoom_gateway.quality.ka10063 import (
    POLICY_VERSION as KA10063_POLICY_VERSION,
    QualityEvaluation as Ka10063QualityEvaluation,
    evaluate_ka10063_candidate,
)
from ai_kiwoom_gateway.quality.ka90005 import (
    POLICY_VERSION as KA90005_POLICY_VERSION,
    QualityEvaluation as Ka90005QualityEvaluation,
    evaluate_ka90005_candidate,
)

# Backward-compatible aliases for the original ka90005 exports.
POLICY_VERSION = KA90005_POLICY_VERSION
QualityEvaluation = Ka90005QualityEvaluation

__all__ = [
    "KA10063_POLICY_VERSION",
    "KA90005_POLICY_VERSION",
    "Ka10063QualityEvaluation",
    "Ka90005QualityEvaluation",
    "POLICY_VERSION",
    "QualityEvaluation",
    "evaluate_ka10063_candidate",
    "evaluate_ka90005_candidate",
]
