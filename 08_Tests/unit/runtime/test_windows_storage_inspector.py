from __future__ import annotations

import pytest

from ai_kiwoom_gateway.runtime.windows_storage_inspector import create_windows_inspector


@pytest.mark.skipif(__import__('os').name != 'nt', reason='Windows API only')
def test_windows_inspector_reads_existing_volume_and_attributes(tmp_path):
    inspector = create_windows_inspector()
    assert inspector.exists(str(tmp_path))
    assert inspector.is_directory(str(tmp_path))
    assert inspector.is_reparse_point(str(tmp_path)) is False
    assert inspector.volume_identity(str(tmp_path))


def test_windows_inspector_refuses_non_windows():
    if __import__('os').name == 'nt':
        pytest.skip('non-Windows guard test only')
    with pytest.raises(OSError, match='requires Windows'):
        create_windows_inspector()
