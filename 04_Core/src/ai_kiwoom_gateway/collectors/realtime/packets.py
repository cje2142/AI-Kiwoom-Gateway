"""Kiwoom realtime WebSocket control-packet builders."""

from __future__ import annotations

from typing import Any


def _validate_group_no(group_no: str) -> None:
    if not group_no or len(group_no) > 4:
        raise ValueError("group_no must be 1..4 characters")


def _validate_types(types: list[str]) -> None:
    if not types:
        raise ValueError("types is required")
    unsupported = sorted(set(types) - {"0B", "0D"})
    if unsupported:
        raise ValueError(f"unsupported realtime types: {unsupported}")


def _validate_items(items: list[str]) -> None:
    if not items:
        raise ValueError("items is required")
    if any(not str(item).strip() for item in items):
        raise ValueError("items must not contain empty symbols")


def build_reg_packet(
    items: list[str],
    types: list[str],
    *,
    group_no: str = "1",
    refresh: str = "1",
) -> dict[str, Any]:
    _validate_group_no(group_no)
    _validate_items(items)
    _validate_types(types)
    if refresh not in {"0", "1"}:
        raise ValueError("refresh must be 0 or 1")

    return {
        "trnm": "REG",
        "grp_no": group_no,
        "refresh": refresh,
        "data": [
            {
                "item": list(items),
                "type": list(types),
            }
        ],
    }


def build_remove_packet(
    items: list[str],
    types: list[str],
    *,
    group_no: str = "1",
) -> dict[str, Any]:
    _validate_group_no(group_no)
    _validate_items(items)
    _validate_types(types)

    return {
        "trnm": "REMOVE",
        "grp_no": group_no,
        "data": [
            {
                "item": list(items),
                "type": list(types),
            }
        ],
    }
