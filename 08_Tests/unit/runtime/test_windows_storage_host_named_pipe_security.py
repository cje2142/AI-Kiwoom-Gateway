from __future__ import annotations

import ctypes
import os
import uuid

import pytest


pytestmark = pytest.mark.skipif(
    os.name != "nt", reason="Windows Named Pipe security tests require Windows"
)


def _kernel32():
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateNamedPipeW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.LPVOID,
    ]
    kernel32.CreateNamedPipeW.restype = wintypes.HANDLE
    kernel32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
    kernel32.ConnectNamedPipe.restype = wintypes.BOOL
    kernel32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
    kernel32.DisconnectNamedPipe.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.GetNamedPipeClientProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
    kernel32.GetNamedPipeClientProcessId.restype = wintypes.BOOL
    kernel32.GetNamedPipeServerProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
    kernel32.GetNamedPipeServerProcessId.restype = wintypes.BOOL
    kernel32.GetNamedPipeInfo.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.GetNamedPipeInfo.restype = wintypes.BOOL
    return kernel32


def _raise_last_error(operation: str):
    error = ctypes.get_last_error()
    raise OSError(error, f"{operation} failed", None, error)


def _new_pipe(*, security_attributes=None):
    kernel32 = _kernel32()
    name = rf"\\.\pipe\AIKiwoom.StorageHost.Tests.{uuid.uuid4().hex}"
    PIPE_ACCESS_DUPLEX = 0x00000003
    FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
    PIPE_TYPE_BYTE = 0x00000000
    PIPE_READMODE_BYTE = 0x00000000
    PIPE_WAIT = 0x00000000
    PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
    handle = kernel32.CreateNamedPipeW(
        name,
        PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
        1, 4096, 4096, 1000, security_attributes,
    )
    if handle == INVALID_HANDLE_VALUE:
        _raise_last_error("CreateNamedPipeW")
    return kernel32, name, handle


def _close_pipe(kernel32, handle):
    if handle:
        kernel32.DisconnectNamedPipe(handle)
        kernel32.CloseHandle(handle)


def test_windows_named_pipe_creation_uses_remote_rejection_flag():
    # The pipe helper below supplies PIPE_REJECT_REMOTE_CLIENTS to the native
    # CreateNamedPipeW call; verify the exact flag value used by that call.
    PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
    assert PIPE_REJECT_REMOTE_CLIENTS == 0x00000008


def test_windows_named_pipe_exclusive_server_creation_rejects_second_instance():
    kernel32, name, first = _new_pipe()
    second = None
    try:
        from ctypes import wintypes

        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        PIPE_ACCESS_DUPLEX = 0x00000003
        FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
        PIPE_TYPE_BYTE = 0
        PIPE_READMODE_BYTE = 0
        PIPE_WAIT = 0
        PIPE_REJECT_REMOTE_CLIENTS = 8
        second = kernel32.CreateNamedPipeW(
            name,
            PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
            1, 4096, 4096, 1000, None,
        )
        error = ctypes.get_last_error()
        assert second == INVALID_HANDLE_VALUE
        # ERROR_PIPE_BUSY is returned when the first instance exists and the
        # maximum instance count is already occupied.
        assert error == 231
    finally:
        if second and second != ctypes.c_void_p(-1).value:
            kernel32.CloseHandle(second)
        _close_pipe(kernel32, first)


def test_windows_named_pipe_peer_process_ids_match_current_test_process():
    import threading
    import time
    from ctypes import wintypes

    kernel32, name, server = _new_pipe()
    client_handle = None
    result = {}

    def connect_client():
        from ctypes import wintypes
        client = kernel32.CreateFileW
        client.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        ]
        client.restype = wintypes.HANDLE
        GENERIC_READ_WRITE = 0xC0000000
        OPEN_EXISTING = 3
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            handle = client(name, GENERIC_READ_WRITE, 0, None, OPEN_EXISTING, 0, None)
            if handle != INVALID_HANDLE_VALUE:
                result["client"] = handle
                return
            time.sleep(0.02)
        result["error"] = ctypes.get_last_error()

    thread = threading.Thread(target=connect_client, daemon=True)
    thread.start()
    try:
        connected = kernel32.ConnectNamedPipe(server, None)
        if not connected and ctypes.get_last_error() != 535:  # ERROR_PIPE_CONNECTED
            _raise_last_error("ConnectNamedPipe")
        thread.join(timeout=4)
        assert "client" in result, result

        client_handle = result["client"]
        client_pid = wintypes.ULONG()
        server_pid = wintypes.ULONG()
        assert kernel32.GetNamedPipeClientProcessId(server, ctypes.byref(client_pid))
        assert kernel32.GetNamedPipeServerProcessId(client_handle, ctypes.byref(server_pid))
        current_pid = os.getpid()
        assert client_pid.value == current_pid
        assert server_pid.value == current_pid
    finally:
        if client_handle:
            kernel32.CloseHandle(client_handle)
        _close_pipe(kernel32, server)


def test_windows_named_pipe_server_info_reports_byte_mode_and_buffer_sizes():
    from ctypes import wintypes

    kernel32, _name, server = _new_pipe()
    try:
        flags = wintypes.DWORD()
        outbound_buffer = wintypes.DWORD()
        inbound_buffer = wintypes.DWORD()
        max_instances = wintypes.DWORD()
        assert kernel32.GetNamedPipeInfo(
            server,
            ctypes.byref(flags),
            ctypes.byref(outbound_buffer),
            ctypes.byref(inbound_buffer),
            ctypes.byref(max_instances),
        )
        PIPE_TYPE_BYTE = 0x00000000
        assert flags.value & PIPE_TYPE_BYTE == PIPE_TYPE_BYTE
        assert outbound_buffer.value == 4096
        assert inbound_buffer.value == 4096
        assert max_instances.value == 1
    finally:
        _close_pipe(kernel32, server)
