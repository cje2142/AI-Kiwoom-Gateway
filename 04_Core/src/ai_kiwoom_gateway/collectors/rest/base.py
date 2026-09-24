"""Base read-only REST collector pipeline."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.capture.raw_builder import RawCaptureBuilder
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import (
    require_endpoint_allowed,
)
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.models import TransportRequest
from ai_kiwoom_gateway.transport.protocol import RestTransport


EndpointResolver = Callable[[str, bool], EndpointSpec]


def _default_resolver(
    source_endpoint: str,
    execution_enabled: bool,
) -> EndpointSpec:
    return require_endpoint_allowed(
        source_endpoint,
        execution_enabled=execution_enabled,
    )


class BaseRestCollector:
    def __init__(
        self,
        *,
        base_url: str,
        collector_id: str,
        session_id: str,
        timeout_sec: float,
        token_manager: TokenManager,
        transport: RestTransport,
        storage_writer: StorageWriter,
        raw_builder: RawCaptureBuilder | None = None,
        endpoint_resolver: EndpointResolver | None = None,
        execution_enabled: bool = False,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._collector_id = collector_id
        self._session_id = session_id
        self._timeout_sec = timeout_sec
        self._token_manager = token_manager
        self._transport = transport
        self._storage_writer = storage_writer
        self._raw_builder = raw_builder or RawCaptureBuilder()
        self._endpoint_resolver = endpoint_resolver or _default_resolver
        self._execution_enabled = execution_enabled
        self._collector_sequence = 0
        self._sequence_lock = asyncio.Lock()

    async def collect(self, request: CollectorRequest) -> StorageAck:
        endpoint = self._endpoint_resolver(
            request.source_endpoint,
            self._execution_enabled,
        )
        if not endpoint.http_path:
            raise ValueError("enabled endpoint must have a verified http_path")

        token = await self._token_manager.get_valid_token()

        headers = {
            "Content-Type": "application/json",
            "authorization": token.authorization_value,
            "api-id": endpoint.api_id,
        }
        if request.cont_yn is not None:
            headers["cont-yn"] = request.cont_yn
        if request.next_key is not None:
            headers["next-key"] = request.next_key

        body_bytes = json.dumps(
            dict(request.body),
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        transport_request = TransportRequest(
            request_id=request.request_id,
            method=endpoint.http_method,
            url=f"{self._base_url}{endpoint.http_path}",
            headers=headers,
            body=body_bytes,
            timeout_sec=self._timeout_sec,
        )
        response = await self._transport.request(transport_request)

        collector_sequence = await self._next_collector_sequence()
        capture = self._raw_builder.build_rest_capture(
            session_id=self._session_id,
            collector_id=self._collector_id,
            collector_sequence=collector_sequence,
            request=request,
            endpoint=endpoint,
            response=response,
        )
        return await self._storage_writer.submit(capture)

    async def _next_collector_sequence(self) -> int:
        async with self._sequence_lock:
            self._collector_sequence += 1
            return self._collector_sequence
