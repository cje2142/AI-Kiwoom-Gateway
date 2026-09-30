from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
P=ROOT/"10_Research"/"market_master_c5_research.py"
spec=importlib.util.spec_from_file_location("c5research",P)
m=importlib.util.module_from_spec(spec); assert spec and spec.loader
spec.loader.exec_module(m)

def test_sma_constant_and_trend():
    assert m.sma([10.0]*20,20)==10.0
    assert m.sma(list(range(1,21)),20)==10.5

def test_rsi_wilder_extremes():
    assert m.rsi_wilder(list(range(1,12)),9)==100.0
    assert m.rsi_wilder([10.0]*12,9)==50.0

def test_macd_constant_is_zero():
    a,b,c=m.macd([100.0]*50)
    assert abs(a)<1e-12 and abs(b)<1e-12 and abs(c)<1e-12

def test_clv_bounds_and_center():
    assert m.clv(110,90,100)==0.0
    assert m.clv(110,90,110)==1.0
    assert m.clv(110,90,90)==-1.0

def test_daily_return():
    assert abs(m.daily_return(101,100)-0.01)<1e-12

def test_readiness_keeps_vwap_pending():
    assert m.READINESS["vwap"]=="PENDING_TURNOVER_VOLUME_UNIT_VALIDATION"
