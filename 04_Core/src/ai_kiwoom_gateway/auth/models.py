"""Authentication models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass(frozen=True, repr=False)
class AccessToken:
    token: str = field(repr=False)
    token_type: str
    expires_at: datetime

    def __post_init__(self) -> None:
        if self.expires_at.tzinfo is None:
            raise ValueError("expires_at must be timezone-aware")
        if not self.token:
            raise ValueError("token must be non-empty")
        if not self.token_type:
            raise ValueError("token_type must be non-empty")

    def is_valid(self, *, now: datetime, safety_margin_sec: int = 0) -> bool:
        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        return now + timedelta(seconds=safety_margin_sec) < self.expires_at

    @property
    def authorization_value(self) -> str:
        return f"{self.token_type} {self.token}"

    def __repr__(self) -> str:
        return (
            f"AccessToken(token=<redacted>, token_type={self.token_type!r}, "
            f"expires_at={self.expires_at.isoformat()!r})"
        )
