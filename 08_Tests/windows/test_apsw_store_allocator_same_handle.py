"""Synthetic Windows proof that Store and Allocator use one APSW-owned file.

This is an explicit injection test only. It creates a unique disposable file in
pytest's temporary directory and never uses the runtime/production factory.
"""
from __future__ import annotations

import asyncio
import ctypes
import os
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

import apsw
import pytest

from ai_kiwoom_gateway.storage.apsw_adapter import APSWConnectionAdapter
from ai_kiwoom_gateway.storage.apsw_win32_handle import sqlite_main_db_handle
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows SQLite HANDLE identity proof")

_CREATE_NEW = 1
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_FILE_ID_INFO_CLASS = 18


class _FILE_ID_128(ctypes.Structure):
    _fields_ = [("Identifier", ctypes.c_ubyte * 16)]


class _FILE_ID_INFO(ctypes.Structure):
    _fields_ = [
        ("VolumeSerialNumber", ctypes.c_ulonglong),
        ("FileId", _FILE_ID_128),
    ]


@pytest.fixture
def kernel32():
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    dll.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    dll.CreateFileW.restype = wintypes.HANDLE
    dll.GetFileInformationByHandleEx.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
    ]
    dll.GetFileInformationByHandleEx.restype = wintypes.BOOL
    dll.CloseHandle.argtypes = [wintypes.HANDLE]
    dll.CloseHandle.restype = wintypes.BOOL
    return dll


def _file_identity(kernel32, handle) -> tuple[int, bytes]:
    info = _FILE_ID_INFO()
    if not kernel32.GetFileInformationByHandleEx(
        handle, _FILE_ID_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(info.VolumeSerialNumber), bytes(info.FileId.Identifier)


def _create_new_reservation(kernel32, path: Path):
    handle = kernel32.CreateFileW(
        str(path), _GENERIC_READ | _GENERIC_WRITE,
        _FILE_SHARE_READ | _FILE_SHARE_WRITE,  # deny FILE_SHARE_DELETE
        None, _CREATE_NEW,
        _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    if handle == _INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def test_store_and_allocator_share_sqlite_owned_main_db_handle(kernel32, tmp_path):
    target = Path(tmp_path) / f"store-allocator-handle-{uuid4().hex}.sqlite3"
    reservation = _create_new_reservation(kernel32, target)
    adapter = None
    store = None
    try:
        reserved_identity = _file_identity(kernel32, reservation)
        adapter = APSWConnectionAdapter(apsw.Connection(str(target)))
        store = SQLiteStore(adapter)  # type: ignore[arg-type]
        allocator = StoreSequenceAllocator(adapter, range_size=2)

        # Confirm object identity at both consumer boundaries.
        assert store.connection is adapter
        assert allocator._connection is adapter
        assert store.connection is allocator._connection

        # Critical assertion: this HANDLE is queried from the exact APSW
        # connection injected above, not a second path-opened connection.
        sqlite_handle = sqlite_main_db_handle(adapter._raw)
        sqlite_identity = _file_identity(kernel32, sqlite_handle)
        assert sqlite_identity == reserved_identity

        # Exercise real Store schema and Allocator SQL on that same handle.
        schema = Path("04_Core/storage/schema_v0.2.sql")
        store.initialize_schema(schema, expected_version="0.2")
        assert asyncio.run(allocator.next_sequence()) == 1
        assert asyncio.run(allocator.next_sequence()) == 2
        assert not adapter.in_transaction

        # The reservation handle prevents rename/delete while the SQLite
        # connection is alive, demonstrating exclusive directory-entry pinning.
        with pytest.raises(PermissionError):
            target.rename(target.with_name(target.name + ".renamed"))
        with pytest.raises(PermissionError):
            target.unlink()

        # Query again after Store/Allocator work: same SQLite connection/file.
        assert _file_identity(kernel32, sqlite_main_db_handle(adapter._raw)) == reserved_identity
        assert list(adapter.execute("PRAGMA integrity_check").fetchall())[0][0] == "ok"
    finally:
        if store is not None:
            store.close()
        elif adapter is not None:
            adapter.close()
        if not kernel32.CloseHandle(reservation):
            raise ctypes.WinError(ctypes.get_last_error())

    # Ensure test leaves no artifact behind.
    target.unlink(missing_ok=True)
    assert not target.exists()
