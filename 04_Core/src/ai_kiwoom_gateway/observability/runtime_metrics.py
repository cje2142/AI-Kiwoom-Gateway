"""Internal runtime observability counters.

These metrics are operational state only. They are not part of the frozen
market-data contract and never contain credentials or broker account data.
"""

from __future__ import annotations

import json
import os
import threading
import time
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


OPS_RUNTIME_METRICS_DIR_ENV = "AI_KIWOOM_OPS_RUNTIME_METRICS_DIR"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RuntimeMetricsRecorder:
    def __init__(self, snapshot_dir: str | Path | None = None) -> None:
        self._lock = threading.Lock()
        self._snapshot_dir = Path(snapshot_dir) if snapshot_dir else None
        self._started_at_utc = _utc_now()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        self._snapshot_name = f"process_{os.getpid()}_{stamp}.json"
        self._state: dict[str, Any] = {
            "schema_version": "0.1",
            "scope": "INTERNAL_RUNTIME_ONLY",
            "process_id": os.getpid(),
            "started_at_utc": self._started_at_utc,
            "updated_at_utc": self._started_at_utc,
            "rest": {
                "request_count": 0,
                "success_count": 0,
                "failure_count": 0,
                "consecutive_error_count": 0,
                "last_http_status": None,
                "last_error_code": None,
                "retry_count": 0,
                "backoff_count": 0,
                "retry_policy": "NONE_V0_1",
                "error_scope": "HTTP_TRANSPORT_ONLY",
            },
            "sqlite": {
                "write_attempt_count": 0,
                "write_success_count": 0,
                "write_failure_count": 0,
                "consecutive_write_failure_count": 0,
                "last_error_code": None,
                "scope": "SQLITE_STORE_WRITES",
            },
            "storage_pipeline": {
                "write_attempt_count": 0,
                "success_count": 0,
                "failure_count": 0,
                "consecutive_failure_count": 0,
                "last_error_code": None,
                "scope": "RAW_CAPTURE_STORAGE_WRITER",
            },
            "metrics_persistence": {
                "snapshot_attempt_count": 0,
                "snapshot_success_count": 0,
                "snapshot_failure_count": 0,
                "consecutive_failure_count": 0,
                "replace_retry_count": 0,
                "last_error_code": None,
                "scope": "OPS_RUNTIME_SNAPSHOT_ONLY",
            },
        }

    @classmethod
    def from_environment(cls) -> "RuntimeMetricsRecorder":
        raw = os.environ.get(OPS_RUNTIME_METRICS_DIR_ENV)
        return cls(raw if raw and raw.strip() else None)

    @property
    def persistence_enabled(self) -> bool:
        return self._snapshot_dir is not None

    def record_rest_success(self, http_status: int) -> None:
        with self._lock:
            rest = self._state["rest"]
            rest["request_count"] += 1
            rest["success_count"] += 1
            rest["consecutive_error_count"] = 0
            rest["last_http_status"] = int(http_status)
            rest["last_error_code"] = None
            self._touch_and_persist_locked()

    def record_rest_failure(
        self,
        error_code: str,
        *,
        http_status: int | None = None,
    ) -> None:
        with self._lock:
            rest = self._state["rest"]
            rest["request_count"] += 1
            rest["failure_count"] += 1
            rest["consecutive_error_count"] += 1
            rest["last_http_status"] = http_status
            rest["last_error_code"] = str(error_code)
            self._touch_and_persist_locked()

    def record_sqlite_write_success(self) -> None:
        with self._lock:
            sqlite = self._state["sqlite"]
            sqlite["write_attempt_count"] += 1
            sqlite["write_success_count"] += 1
            sqlite["consecutive_write_failure_count"] = 0
            sqlite["last_error_code"] = None
            self._touch_and_persist_locked()

    def record_sqlite_write_failure(self, error_code: str) -> None:
        with self._lock:
            sqlite = self._state["sqlite"]
            sqlite["write_attempt_count"] += 1
            sqlite["write_failure_count"] += 1
            sqlite["consecutive_write_failure_count"] += 1
            sqlite["last_error_code"] = str(error_code)
            self._touch_and_persist_locked()

    def record_storage_pipeline_success(self) -> None:
        with self._lock:
            pipeline = self._state["storage_pipeline"]
            pipeline["write_attempt_count"] += 1
            pipeline["success_count"] += 1
            pipeline["consecutive_failure_count"] = 0
            pipeline["last_error_code"] = None
            self._touch_and_persist_locked()

    def record_storage_pipeline_failure(self, error_code: str) -> None:
        with self._lock:
            pipeline = self._state["storage_pipeline"]
            pipeline["write_attempt_count"] += 1
            pipeline["failure_count"] += 1
            pipeline["consecutive_failure_count"] += 1
            pipeline["last_error_code"] = str(error_code)
            self._touch_and_persist_locked()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._state)

    def _touch_and_persist_locked(self) -> None:
        self._state["updated_at_utc"] = _utc_now()
        if self._snapshot_dir is None:
            return
        self._persist_snapshot_best_effort_locked()

    def _persist_snapshot_best_effort_locked(self) -> None:
        persistence = self._state["metrics_persistence"]
        persistence["snapshot_attempt_count"] += 1
        try:
            self._snapshot_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._record_persistence_failure_locked(exc)
            return

        path = self._snapshot_dir / self._snapshot_name
        retry_delays = (0.0, 0.01, 0.02, 0.05, 0.1)
        last_error: OSError | None = None
        for attempt_index, delay_sec in enumerate(retry_delays):
            if delay_sec > 0:
                time.sleep(delay_sec)
            if attempt_index > 0:
                persistence["replace_retry_count"] += 1
            temp = path.with_name(
                f"{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid4().hex}.tmp"
            )
            prior_success = persistence["snapshot_success_count"]
            persistence["snapshot_success_count"] = prior_success + 1
            persistence["consecutive_failure_count"] = 0
            persistence["last_error_code"] = None
            try:
                temp.write_text(
                    json.dumps(self._state, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                os.replace(temp, path)
                return
            except PermissionError as exc:
                persistence["snapshot_success_count"] = prior_success
                last_error = exc
                continue
            except OSError as exc:
                persistence["snapshot_success_count"] = prior_success
                last_error = exc
                break
            finally:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

        if last_error is not None:
            self._record_persistence_failure_locked(last_error)

    def _record_persistence_failure_locked(self, exc: OSError) -> None:
        persistence = self._state["metrics_persistence"]
        persistence["snapshot_failure_count"] += 1
        persistence["consecutive_failure_count"] += 1
        code = getattr(exc, "winerror", None)
        if code is None:
            code = getattr(exc, "errno", None)
        suffix = "" if code is None else f"_{code}"
        persistence["last_error_code"] = f"{type(exc).__name__}{suffix}"


_default_lock = threading.Lock()
_default_recorder: RuntimeMetricsRecorder | None = None

def get_process_runtime_metrics() -> RuntimeMetricsRecorder:
    global _default_recorder
    with _default_lock:
        if _default_recorder is None:
            _default_recorder = RuntimeMetricsRecorder.from_environment()
        return _default_recorder


def reset_process_runtime_metrics_for_tests() -> None:
    global _default_recorder
    with _default_lock:
        _default_recorder = None
