"""Build immutable Final Common Events from Normalized Candidate + DQ."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from ai_kiwoom_gateway.quality.realtime_common import QualityEvaluation


def finalize_candidate(
    candidate: Mapping[str, Any],
    evaluation: QualityEvaluation,
    *,
    sequence: int,
) -> dict[str, Any]:
    if sequence < 0:
        raise ValueError("sequence must be >= 0")

    required = (
        "candidate_id", "source", "source_channel", "source_endpoint",
        "transport", "event_type", "asset_class", "symbol", "market",
        "source_time", "source_time_quality", "received_at",
        "normalized_at", "lineage", "payload",
    )
    missing = [key for key in required if key not in candidate]
    if missing:
        raise ValueError(f"candidate missing fields: {missing}")

    identity = {
        "candidate_id": candidate["candidate_id"],
        "data_quality": evaluation.data_quality,
        "quality_report": evaluation.quality_report,
    }
    event_id = hashlib.sha256(
        json.dumps(
            identity,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    return {
        "schema_version": "0.1",
        "event_id": event_id,
        "candidate_id": candidate["candidate_id"],
        "sequence": sequence,
        "source": candidate["source"],
        "source_channel": candidate["source_channel"],
        "source_endpoint": candidate["source_endpoint"],
        "transport": candidate["transport"],
        "event_type": candidate["event_type"],
        "asset_class": candidate["asset_class"],
        "symbol": candidate["symbol"],
        "market": candidate["market"],
        "source_time": candidate["source_time"],
        "source_time_quality": candidate["source_time_quality"],
        "received_at": candidate["received_at"],
        "normalized_at": candidate["normalized_at"],
        "data_quality": evaluation.data_quality,
        "quality_report": evaluation.quality_report,
        "lineage": dict(candidate["lineage"]),
        "payload": dict(candidate["payload"]),
    }
