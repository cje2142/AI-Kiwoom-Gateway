"""Safe local subprocess bridge from Gateway Shadow Runtime to Master adapters."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence
from uuid import uuid4

from ai_kiwoom_gateway.runtime.shadow import (
    ShadowRunRecorder,
    ShadowRuntimeError,
    bundle_sha256,
    canonical_json_bytes,
)


_ALLOWED_MASTERS = {"AI_MARKET_MASTER", "AI_TRADING_MASTER"}
_ALLOWED_STATUS = {
    "ENGINE_INPUT_READY",
    "DATA_BLOCKED",
    "ADDITIONAL_INPUT_REQUIRED",
    "ENGINE_DECISION",
}
_ENV_ALLOWLIST = {
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "COMSPEC",
    "PATHEXT",
}
_DEFAULT_TIMEOUT_SECONDS = 15.0
_DEFAULT_MAX_STDOUT_BYTES = 262_144
_DEFAULT_MAX_STDERR_BYTES = 65_536


class MasterProcessError(RuntimeError):
    pass


@dataclass(frozen=True)
class MasterProcessConfig:
    master: str
    argv: tuple[str, ...]
    cwd: Path | None = None
    timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS
    max_stdout_bytes: int = _DEFAULT_MAX_STDOUT_BYTES
    max_stderr_bytes: int = _DEFAULT_MAX_STDERR_BYTES

    def validate(self) -> None:
        if self.master not in _ALLOWED_MASTERS:
            raise ValueError("unsupported master")
        if not self.argv or any(not isinstance(x, str) or not x for x in self.argv):
            raise ValueError("argv must contain non-empty strings")
        if not 1 <= self.timeout_seconds <= 120:
            raise ValueError("timeout_seconds must be between 1 and 120")
        if not 1_024 <= self.max_stdout_bytes <= 2_000_000:
            raise ValueError("max_stdout_bytes out of bounds")
        if not 1_024 <= self.max_stderr_bytes <= 1_000_000:
            raise ValueError("max_stderr_bytes out of bounds")
        if self.cwd is not None and not Path(self.cwd).exists():
            raise ValueError("cwd does not exist")


def build_master_request(
    *,
    master: str,
    bundle: Mapping[str, Any],
) -> dict[str, Any]:
    if master not in _ALLOWED_MASTERS:
        raise ValueError("unsupported master")
    digest = bundle_sha256(bundle)
    constraints = bundle.get("constraints")
    if not isinstance(constraints, Mapping):
        raise ShadowRuntimeError("bundle constraints are required")
    if constraints.get("execution_enabled") is not False:
        raise ShadowRuntimeError("bundle execution must remain disabled")
    return {
        "master_request_schema_version": "0.1",
        "request_id": str(uuid4()),
        "master": master,
        "requested_operation": "SHADOW_CONTEXT_GATE",
        "shadow_mode": True,
        "execution_enabled": False,
        "bundle_sha256": digest,
        "consumer_bundle": dict(bundle),
    }


def invoke_master_process(
    *,
    config: MasterProcessConfig,
    request: Mapping[str, Any],
) -> dict[str, Any]:
    config.validate()
    _validate_request_for_config(config, request)

    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _ENV_ALLOWLIST
    }
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    try:
        completed = subprocess.run(
            list(config.argv),
            input=canonical_json_bytes(dict(request)),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(config.cwd) if config.cwd is not None else None,
            env=env,
            shell=False,
            check=False,
            timeout=config.timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise MasterProcessError(
            f"{config.master} adapter timed out"
        ) from exc
    except OSError as exc:
        raise MasterProcessError(
            f"{config.master} adapter failed to start"
        ) from exc

    if len(completed.stdout) > config.max_stdout_bytes:
        raise MasterProcessError("master adapter stdout exceeds limit")
    if len(completed.stderr) > config.max_stderr_bytes:
        raise MasterProcessError("master adapter stderr exceeds limit")
    if completed.returncode != 0:
        raise MasterProcessError(
            f"{config.master} adapter exited with code {completed.returncode}"
        )

    try:
        response = json.loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MasterProcessError("master adapter returned invalid JSON") from exc
    if not isinstance(response, Mapping):
        raise MasterProcessError("master adapter response must be an object")
    normalized = dict(response)
    _validate_response(config=config, response=normalized)
    return normalized


def process_bundle_with_master(
    *,
    recorder: ShadowRunRecorder,
    config: MasterProcessConfig,
    bundle: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    locked = recorder.record_bundle(bundle)
    request = build_master_request(master=config.master, bundle=bundle)
    if request["bundle_sha256"] != locked["bundle_sha256"]:
        raise MasterProcessError("bundle hash changed after snapshot lock")

    response = invoke_master_process(config=config, request=request)
    decision = recorder.record_decision(
        master=config.master,
        input_bundle_sha256=locked["bundle_sha256"],
        decision_payload={
            "adapter_response_schema_version": response[
                "master_response_schema_version"
            ],
            "adapter_version": response["adapter_version"],
            "adapter_status": response["status"],
            "master_execution_performed": response[
                "master_execution_performed"
            ],
            "execution_enabled": response["execution_enabled"],
            "master_payload": response["decision_payload"],
        },
    )
    return locked, decision


def _validate_request_for_config(
    config: MasterProcessConfig,
    request: Mapping[str, Any],
) -> None:
    if request.get("master_request_schema_version") != "0.1":
        raise MasterProcessError("unsupported request schema")
    if request.get("master") != config.master:
        raise MasterProcessError("request/config master mismatch")
    if request.get("requested_operation") != "SHADOW_CONTEXT_GATE":
        raise MasterProcessError("unsupported requested operation")
    if request.get("shadow_mode") is not True:
        raise MasterProcessError("shadow mode required")
    if request.get("execution_enabled") is not False:
        raise MasterProcessError("execution must remain disabled")
    bundle = request.get("consumer_bundle")
    if not isinstance(bundle, Mapping):
        raise MasterProcessError("consumer bundle missing")
    if request.get("bundle_sha256") != bundle_sha256(bundle):
        raise MasterProcessError("request bundle hash mismatch")


def _validate_response(
    *,
    config: MasterProcessConfig,
    response: Mapping[str, Any],
) -> None:
    if response.get("master_response_schema_version") != "0.1":
        raise MasterProcessError("unsupported master response schema")
    if response.get("master") != config.master:
        raise MasterProcessError("response master mismatch")
    if not isinstance(response.get("adapter_version"), str):
        raise MasterProcessError("adapter_version missing")
    if response.get("status") not in _ALLOWED_STATUS:
        raise MasterProcessError("invalid master adapter status")
    if response.get("master_execution_performed") not in {True, False}:
        raise MasterProcessError("master_execution_performed must be boolean")
    if response.get("execution_enabled") is not False:
        raise MasterProcessError("master adapter enabled execution")
    if not isinstance(response.get("decision_payload"), Mapping):
        raise MasterProcessError("decision_payload missing")
