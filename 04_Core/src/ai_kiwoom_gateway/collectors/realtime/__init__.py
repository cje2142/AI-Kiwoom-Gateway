"""Realtime collector package.

Keep package initialization intentionally lightweight. Import concrete
components from their modules directly to avoid circular initialization between
the Raw builder and collector core.
"""

__all__: list[str] = []
