import pytest

from ai_kiwoom_gateway.consumer.hub import SnapshotHub


@pytest.mark.asyncio
async def test_slow_subscriber_keeps_only_latest_snapshot() -> None:
    hub = SnapshotHub()
    queue = await hub.subscribe("futures:A016C000")
    await hub.publish("futures:A016C000", {"n": 1})
    await hub.publish("futures:A016C000", {"n": 2})
    assert (await queue.get())["n"] == 2
    await hub.unsubscribe("futures:A016C000", queue)
    assert await hub.subscriber_count("futures:A016C000") == 0
