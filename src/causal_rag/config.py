"""Paths, versioned configuration and the sealed protected window."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "configs"
EXTERNAL = Path(os.environ.get("CAUSAL_RAG_EXTERNAL", ROOT / "external"))
DERIVED = EXTERNAL / "derived"           # restricted-derived tables (Bloomberg) live here, never in git
OUTPUTS = ROOT / "outputs"
NY = "America/New_York"


class SealedWindowError(RuntimeError):
    """Raised when anything asks for data or evaluation in the protected test window."""


@lru_cache(maxsize=None)
def load_config(name: str) -> dict:
    return json.loads((CONFIGS / name).read_text())


def protocol() -> dict:
    return load_config("protocol_v1.json")


def sealed_from() -> pd.Timestamp:
    return pd.Timestamp(protocol()["sealed_from"])


def assert_not_sealed(ts, what: str = "request") -> None:
    t = pd.Timestamp(ts)
    if t.tzinfo is not None:
        t = t.tz_convert(NY).tz_localize(None)
    if t >= sealed_from():
        raise SealedWindowError(f"{what} at {t} touches the protected test window (sealed from {sealed_from().date()})")


def truncate_sealed(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """Drop every row dated in the protected window. Applied at load time, before any computation."""
    d = pd.to_datetime(df[date_col])
    if getattr(d.dt, "tz", None) is not None:
        d = d.dt.tz_convert(NY).dt.tz_localize(None)
    return df.loc[d < sealed_from()].copy()


def month_range(start: str, end: str) -> list[str]:
    return [str(p) for p in pd.period_range(start, end, freq="M")]


def window_months(name: str) -> list[str]:
    w = protocol()["windows"][name]
    if name == "protected_test":
        raise SealedWindowError("the protected test window is sealed in Phase 1")
    return month_range(w["start"], w["end"])
