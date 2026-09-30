from __future__ import annotations

from math import isfinite
from typing import Sequence


def _valid(values: Sequence[float]) -> list[float]:
    out = [float(v) for v in values]
    if not out or not all(isfinite(v) for v in out):
        raise ValueError("finite non-empty series required")
    return out


def sma(values: Sequence[float], window: int) -> float:
    xs = _valid(values)
    if window <= 0 or len(xs) < window:
        raise ValueError("insufficient history")
    return sum(xs[-window:]) / window


def ema_series(values: Sequence[float], period: int) -> list[float]:
    xs = _valid(values)
    if period <= 0 or len(xs) < period:
        raise ValueError("insufficient history")
    seed = sum(xs[:period]) / period
    alpha = 2.0 / (period + 1.0)
    out = [seed]
    for x in xs[period:]:
        out.append(alpha * x + (1.0 - alpha) * out[-1])
    return out


def rsi_wilder(values: Sequence[float], period: int = 9) -> float:
    xs = _valid(values)
    if len(xs) < period + 1:
        raise ValueError("insufficient history")
    deltas = [b - a for a, b in zip(xs, xs[1:])]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for g, l in zip(gains[period:], losses[period:]):
        avg_gain = ((period - 1) * avg_gain + g) / period
        avg_loss = ((period - 1) * avg_loss + l) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def _ema_aligned(values: Sequence[float], period: int) -> list[float]:
    xs = _valid(values)
    seed = sum(xs[:period]) / period
    alpha = 2.0 / (period + 1.0)
    out = [seed]
    for x in xs[period:]:
        out.append(alpha * x + (1.0 - alpha) * out[-1])
    return out


def macd(values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[float, float, float]:
    xs = _valid(values)
    if len(xs) < slow + signal - 1:
        raise ValueError("insufficient history")
    fast_all = _ema_aligned(xs, fast)
    slow_all = _ema_aligned(xs, slow)
    start = slow - fast
    line = [f - s for f, s in zip(fast_all[start:], slow_all)]
    sig = ema_series(line, signal)[-1]
    m = line[-1]
    return m, sig, m - sig


def clv(high: float, low: float, close: float) -> float:
    high, low, close = float(high), float(low), float(close)
    if not all(isfinite(v) for v in (high, low, close)) or high <= low:
        raise ValueError("valid High > Low required")
    value = 2.0 * (close - low) / (high - low) - 1.0
    return max(-1.0, min(1.0, value))


def daily_return(close: float, previous_close: float) -> float:
    close, previous_close = float(close), float(previous_close)
    if previous_close <= 0:
        raise ValueError("positive previous_close required")
    return close / previous_close - 1.0


READINESS = {
    "ma": "SOURCE_READY_AFTER_HISTORY_VALIDATION",
    "rsi": "SOURCE_READY_AFTER_HISTORY_VALIDATION",
    "macd": "SOURCE_READY_AFTER_HISTORY_VALIDATION",
    "session_structure": "SOURCE_READY_AFTER_DAILY_OHLC_VALIDATION",
    "vwap": "PENDING_TURNOVER_VOLUME_UNIT_VALIDATION",
}
