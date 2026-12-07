from __future__ import annotations

import json

import pytest

from ai_kiwoom_gateway.runtime.storage_host_readiness_protocol import (
    MAX_MESSAGE_BYTES,
    PROTOCOL_VERSION,
    ReadinessMessage,
    ReadinessProtocolError,
    decode_message,
    encode_message,
)


INSTANCE = "test-storage-host"
MESSAGE_ID = "req-001"


def _message(message_type="GET_STATUS", payload=None, *, message_id=MESSAGE_ID):
    return ReadinessMessage(
        protocol_version=PROTOCOL_VERSION,
        instance_id=INSTANCE,
        message_id=message_id,
        type=message_type,
        payload={} if payload is None else payload,
    )


def _raw(envelope):
    return json.dumps(envelope, separators=(",", ":")).encode("utf-8")


def _status_payload(*, host_state="READY", readiness="READY", healthy=True, runners=None):
    return {
        "host_state": host_state,
        "readiness": readiness,
        "healthy": healthy,
        "runners": {} if runners is None else runners,
    }


def test_fake_transport_round_trip_request_and_response():
    request = encode_message(_message())
    decoded_request = decode_message(
        request, expected_instance_id=INSTANCE, allowed_types=frozenset({"GET_STATUS"})
    )
    assert decoded_request.type == "GET_STATUS"
    assert decoded_request.payload == {}

    response = encode_message(
        _message("STATUS", _status_payload(), message_id=decoded_request.message_id)
    )
    decoded_response = decode_message(
        response,
        expected_instance_id=INSTANCE,
        expected_message_id=MESSAGE_ID,
        allowed_types=frozenset({"STATUS"}),
    )
    assert decoded_response.payload["readiness"] == "READY"


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"not-json",
        b"\xff",
        b'{"protocol_version":1,"instance_id":"test-storage-host","message_id":"x","type":"GET_STATUS","payload":{},"extra":1}',
    ],
)
def test_decode_rejects_invalid_or_malformed_frames(raw):
    with pytest.raises(ReadinessProtocolError):
        decode_message(raw, expected_instance_id=INSTANCE)


def test_decode_rejects_oversized_frame():
    raw = b" " * (MAX_MESSAGE_BYTES + 1)
    with pytest.raises(ReadinessProtocolError, match="oversized"):
        decode_message(raw, expected_instance_id=INSTANCE)


def test_encode_rejects_oversized_frame():
    # A legal STOP reason is bounded to 160 characters, so exercise the
    # encoded-frame limit with a bounded STATUS runner map instead.
    runners = {f"runner-{index:02d}": "RUNNING" for index in range(32)}
    payload = _status_payload(runners=runners)
    # Expand legal UTF-8 runner names to cross the frame limit without
    # violating per-field bounds.
    payload["runners"] = {f"r{index:02d}-" + ("x" * 64): "RUNNING" for index in range(32)}
    # The protocol deliberately caps runner names at 64 characters.
    # Use 32 valid 64-character names and more multibyte characters in the
    # instance/message envelope is not possible, so size the map by JSON key
    # escaping overhead while keeping each name inside the schema limit.
    payload["runners"] = {(chr(0x1F600) * 64) + str(index): "RUNNING" for index in range(32)}
    with pytest.raises(ReadinessProtocolError, match="4 KiB"):
        encode_message(_message("STATUS", payload))


def test_decode_rejects_wrong_protocol_version():
    raw = _raw({
        "protocol_version": 2,
        "instance_id": INSTANCE,
        "message_id": MESSAGE_ID,
        "type": "GET_STATUS",
        "payload": {},
    })
    with pytest.raises(ReadinessProtocolError, match="version"):
        decode_message(raw, expected_instance_id=INSTANCE)


def test_decode_rejects_wrong_instance_and_message_id():
    raw = encode_message(_message())
    with pytest.raises(ReadinessProtocolError, match="instance_id"):
        decode_message(raw, expected_instance_id="another-instance")
    with pytest.raises(ReadinessProtocolError, match="message_id"):
        decode_message(
            raw, expected_instance_id=INSTANCE, expected_message_id="other-request"
        )


def test_decode_rejects_wrong_direction_message():
    raw = encode_message(_message("STOP", {"reason": "operator request"}))
    with pytest.raises(ReadinessProtocolError, match="not allowed"):
        decode_message(
            raw, expected_instance_id=INSTANCE,
            allowed_types=frozenset({"PING", "GET_STATUS"})
        )


@pytest.mark.parametrize(
    "message",
    [
        _message("GET_STATUS", {"unexpected": True}),
        _message("STOP", {"reason": 42}),
        _message("STOP", {"reason": "x" * 161}),
        _message("STATUS", _status_payload(host_state="READY", readiness="STARTING")),
        _message("STATUS", _status_payload(host_state="READY", healthy=False)),
        _message("STATUS", _status_payload(runners={"feed": "FAILED"})),
        _message("STOP_ACCEPTED", {"host_state": "CLOSED"}),
        _message("STOPPED", {"host_state": "STOPPING"}),
        _message("FAILED", {"host_state": "READY", "error_code": "BAD_STATE"}),
        _message("ERROR", {"code": "bad lowercase", "retryable": False}),
    ],
)
def test_encode_rejects_invalid_payloads(message):
    with pytest.raises(ReadinessProtocolError):
        encode_message(message)


def test_decode_rejects_unknown_type_and_json_nan():
    unknown = _raw({
        "protocol_version": 1,
        "instance_id": INSTANCE,
        "message_id": MESSAGE_ID,
        "type": "RUN_COMMAND",
        "payload": {},
    })
    with pytest.raises(ReadinessProtocolError, match="unknown"):
        decode_message(unknown, expected_instance_id=INSTANCE)

    non_finite = (
        b'{"protocol_version":1,"instance_id":"test-storage-host",'
        b'"message_id":"req-001","type":"ERROR",'
        b'"payload":{"code":"FAILED","retryable":NaN}}'
    )
    with pytest.raises(ReadinessProtocolError):
        decode_message(non_finite, expected_instance_id=INSTANCE)


def test_failed_and_stop_acknowledgements_are_distinct_protocol_states():
    accepted = decode_message(
        encode_message(_message("STOP_ACCEPTED", {"host_state": "STOPPING"})),
        expected_instance_id=INSTANCE,
    )
    stopped = decode_message(
        encode_message(_message("STOPPED", {"host_state": "CLOSED"})),
        expected_instance_id=INSTANCE,
    )
    failed = decode_message(
        encode_message(_message("FAILED", {"host_state": "FAILED", "error_code": "RUNNER_FAILED"})),
        expected_instance_id=INSTANCE,
    )
    assert accepted.payload["host_state"] == "STOPPING"
    assert stopped.payload["host_state"] == "CLOSED"
    assert failed.payload["host_state"] == "FAILED"
