import apsw

import pytest

from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator


def _connection() -> apsw.Connection:
    connection = apsw.Connection(":memory:")
    connection.set_row_trace(
        lambda cursor, row: {
            str(column[0]): value
            for column, value in zip(cursor.get_description() or (), row)
        }
    )
    connection.execute(
        "CREATE TABLE sequence_allocator ("
        "name TEXT PRIMARY KEY, "
        "next_value INTEGER NOT NULL"
        ")"
    )
    connection.execute(
        "INSERT INTO sequence_allocator(name, next_value) VALUES (?, ?)",
        ("store_sequence", 1),
    )
    return connection


@pytest.mark.asyncio
async def test_allocator_consumes_reserved_range() -> None:
    connection = _connection()
    allocator = StoreSequenceAllocator(connection, range_size=3)

    assert await allocator.next_sequence() == 1
    assert await allocator.next_sequence() == 2
    assert await allocator.next_sequence() == 3
    assert await allocator.next_sequence() == 4

    next_value = connection.execute(
        "SELECT next_value FROM sequence_allocator "
        "WHERE name = 'store_sequence'"
    ).fetchone()["next_value"]
    assert next_value == 7


@pytest.mark.asyncio
async def test_unused_reserved_numbers_are_not_reused_by_new_allocator() -> None:
    connection = _connection()
    first = StoreSequenceAllocator(connection, range_size=3)
    assert await first.next_sequence() == 1

    second = StoreSequenceAllocator(connection, range_size=3)
    assert await second.next_sequence() == 4
