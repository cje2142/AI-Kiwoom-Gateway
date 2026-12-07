"""Versioned, bounded protocol for the Storage Host local IPC control channel.

Transport-independent by design: this module knows nothing about Windows
handles, Named Pipes, sockets, Runtime construction, or process activation.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping


PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 4 * 1024

REQUEST_TYPES = frozenset({"PING", "GET_STATUS", "STOP"})
RESPONSE_TYPES = frozenset(
    {"PONG", "STATUS", "STOP_ACCEPTED", "STOPPED", "ERROR", "FAILED"}
)
HOST_STATES = frozenset(
    {"NOT_READY", "STARTING", "READY", "FAILED", "STOPPING", "CLOSED"}
)
_INSTANCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_MESSAGE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_ERROR_CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")


class ReadinessProtocolError(ValueError):
    """Raised when an IPC message violates the v0.1 protocol contract."""


@dataclass(frozen=True)
class ReadinessMessage:
    protocol_version: int
    instance_id: str
    message_id: str
    type: str
    payload: Mapping[str, Any]


def _validate_common(
    *, protocol_version: int, instance_id: str, message_id: str, message_type: str
) -> None:
    if isinstance(protocol_version, bool) or protocol_version != PROTOCOL_VERSION:
        raise ReadinessProtocolError("unsupported protocol version")
    if not isinstance(instance_id, str) or not _INSTANCE_ID_RE.fullmatch(instance_id):
        raise ReadinessProtocolError("invalid instance_id")
    if not isinstance(message_id, str) or not _MESSAGE_ID_RE.fullmatch(message_id):
        raise ReadinessProtocolError("invalid message_id")
    if not isinstance(message_type, str):
        raise ReadinessProtocolError("invalid message type")
    if message_type not in REQUEST_TYPES | RESPONSE_TYPES:
        raise ReadinessProtocolError("unknown message type")


def _validate_payload(message_type: str, payload: Mapping[str, Any]) -> None:
    if not isinstance(payload, Mapping):
        raise ReadinessProtocolError("payload must be an object")

    if message_type in {"PING", "GET_STATUS"}:
        if dict(payload):
            raise ReadinessProtocolError(f"{message_type} payload must be empty")
        return

    if message_type == "STOP":
        if set(payload) - {"reason"}:
            raise ReadinessProtocolError("STOP payload contains unknown fields")
        reason = payload.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 160:
            raise ReadinessProtocolError("invalid STOP reason")
        return

    if message_type == "PONG":
        if set(payload) != {"host_state", "readiness"}:
            raise ReadinessProtocolError("PONG payload shape mismatch")
        _validate_state(payload["host_state"], payload["readiness"])
        return

    if message_type == "STATUS":
        required = {"host_state", "readiness", "healthy", "runners"}
        if set(payload) != required:
            raise ReadinessProtocolError("STATUS payload shape mismatch")
        _validate_state(payload["host_state"], payload["readiness"])
        if not isinstance(payload["healthy"], bool):
            raise ReadinessProtocolError("STATUS healthy must be boolean")
        runners = payload["runners"]
        if not isinstance(runners, Mapping) or len(runners) > 32:
            raise ReadinessProtocolError("STATUS runners must be a bounded object")
        for name, state in runners.items():
            if (
                not isinstance(name, str)
                or not name
                or len(name) > 64
                or not isinstance(state, str)
                or state not in {"STARTING", "RUNNING", "FAILED", "DONE", "CANCELLED"}
            ):
                raise ReadinessProtocolError("invalid runner status")
        if payload["host_state"] == "READY":
            if payload["readiness"] != "READY" or payload["healthy"] is not True:
                raise ReadinessProtocolError("READY status must be healthy")
            if any(state != "RUNNING" for state in runners.values()):
                raise ReadinessProtocolError("READY status contains non-running runner")
        return

    if message_type == "STOP_ACCEPTED":
        if payload != {"host_state": "STOPPING"}:
            raise ReadinessProtocolError("STOP_ACCEPTED must report STOPPING")
        return

    if message_type == "STOPPED":
        if payload != {"host_state": "CLOSED"}:
            raise ReadinessProtocolError("STOPPED must report CLOSED")
        return

    if message_type == "FAILED":
        if set(payload) != {"host_state", "error_code"}:
            raise ReadinessProtocolError("FAILED payload shape mismatch")
        if payload["host_state"] != "FAILED":
            raise ReadinessProtocolError("FAILED event must report FAILED")
        if not isinstance(payload["error_code"], str) or not _ERROR_CODE_RE.fullmatch(payload["error_code"]):
            raise ReadinessProtocolError("invalid sanitized error code")
        return

    if message_type == "ERROR":
        if set(payload) != {"code", "retryable"}:
            raise ReadinessProtocolError("ERROR payload shape mismatch")
        if not isinstance(payload["code"], str) or not _ERROR_CODE_RE.fullmatch(payload["code"]):
            raise ReadinessProtocolError("invalid sanitized error code")
        if not isinstance(payload["retryable"], bool):
            raise ReadinessProtocolError("ERROR retryable must be boolean")
        return


def _validate_state(host_state: Any, readiness: Any) -> None:
    if not isinstance(host_state, str) or host_state not in HOST_STATES:
        raise ReadinessProtocolError("invalid host_state")
    if not isinstance(readiness, str) or readiness not in HOST_STATES:
        raise ReadinessProtocolError("invalid readiness")


def encode_message(message: ReadinessMessage) -> bytes:
    """Validate and encode one compact UTF-8 JSON protocol frame."""
    _validate_common(
        protocol_version=message.protocol_version,
        instance_id=message.instance_id,
        message_id=message.message_id,
        message_type=message.type,
    )
    _validate_payload(message.type, message.payload)
    envelope = {
        "protocol_version": message.protocol_version,
        "instance_id": message.instance_id,
        "message_id": message.message_id,
        "type": message.type,
        "payload": dict(message.payload),
    }
    try:
        encoded = json.dumps(
            envelope, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ReadinessProtocolError("message is not valid JSON data") from exc
    if len(encoded) > MAX_MESSAGE_BYTES:
        raise ReadinessProtocolError("message exceeds 4 KiB limit")
    return encoded


def decode_message(
    raw: bytes, *, expected_instance_id: str, expected_message_id: str | None = None,
    allowed_types: frozenset[str] | None = None,
) -> ReadinessMessage:
    """Decode a single complete frame with strict identity/schema checks."""
    if not isinstance(raw, bytes):
        raise ReadinessProtocolError("frame must be bytes")
    if not raw or len(raw) > MAX_MESSAGE_BYTES:
        raise ReadinessProtocolError("empty or oversized frame")
    try:
        decoded_text = raw.decode("utf-8", errors="strict")
        envelope = json.loads(
            decoded_text,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                ReadinessProtocolError("non-finite JSON number is forbidden")
            ),
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ReadinessProtocolError("frame is not valid UTF-8 JSON") from exc
    if not isinstance(envelope, dict):
        raise ReadinessProtocolError("message envelope must be an object")
    required = {"protocol_version", "instance_id", "message_id", "type", "payload"}
    if set(envelope) != required:
        raise ReadinessProtocolError("message envelope shape mismatch")

    _validate_common(
        protocol_version=envelope["protocol_version"],
        instance_id=envelope["instance_id"],
        message_id=envelope["message_id"],
        message_type=envelope["type"],
    )
    if envelope["instance_id"] != expected_instance_id:
        raise ReadinessProtocolError("wrong instance_id")
    if expected_message_id is not None and envelope["message_id"] != expected_message_id:
        raise ReadinessProtocolError("message_id mismatch")
    if allowed_types is not None and envelope["type"] not in allowed_types:
        raise ReadinessProtocolError("message type is not allowed in this direction")

    payload = envelope["payload"]
    _validate_payload(envelope["type"], payload)
    return ReadinessMessage(
        protocol_version=envelope["protocol_version"],
        instance_id=envelope["instance_id"],
        message_id=envelope["message_id"],
        type=envelope["type"],
        payload=dict(payload),
    )
