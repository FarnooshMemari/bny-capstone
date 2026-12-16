"""Point-in-time panel: every value carries the time it became public.

A cell is visible at cutoff T only if its available_at <= T. Phase 1 code reads data only through
`PITPanel.view(T)` or `PITPanel.require(...)`, so a value published after T cannot reach an
estimate made at T. The protected test window is removed before the panel is built.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable

import pandas as pd

from causal_rag.config import NY, assert_not_sealed, sealed_from


class LeakageError(RuntimeError):
    """Raised when a computation would use a value that was not public at its cutoff."""


def to_cutoff(t) -> pd.Timestamp:
    ts = pd.Timestamp(t)
    return ts.tz_localize(NY) if ts.tzinfo is None else ts.tz_convert(NY)


@dataclass
class PITPanel:
    values: pd.DataFrame                      # index: observation date (naive, normalised)
    available_at: pd.DataFrame                # same shape, tz-aware America/New_York
    provenance: Dict[str, dict] = field(default_factory=dict)

    def __post_init__(self):
        if not self.values.index.equals(self.available_at.index) or list(self.values) != list(self.available_at):
            raise ValueError("values and available_at must have identical index and columns")
        if len(self.values) and self.values.index.max() >= sealed_from():
            raise LeakageError("panel contains observations in the protected test window")

    @classmethod
    def from_series(cls, frames: Dict[str, pd.DataFrame], provenance: Dict[str, dict] | None = None) -> "PITPanel":
        """frames: name -> DataFrame(date, value, available_at); one row per date (first-published value)."""
        vals, avail = {}, {}
        for k, f in frames.items():
            f = f.copy()
            f["date"] = pd.to_datetime(f["date"]).dt.normalize()
            f = f[f["date"] < sealed_from()]
            f["available_at"] = pd.to_datetime(f["available_at"])
            if f["available_at"].dt.tz is None:
                f["available_at"] = f["available_at"].dt.tz_localize(NY)
            f["available_at"] = f["available_at"].dt.tz_convert(NY)
            if f["date"].duplicated().any():
                raise ValueError(f"{k}: one row per date expected (choose the first-published version)")
            vals[k] = f.set_index("date")["value"].astype(float)
            avail[k] = f.set_index("date")["available_at"]
        v = pd.DataFrame(vals).sort_index()
        a = pd.DataFrame({k: s.reindex(v.index) for k, s in avail.items()})[list(v)]
        return cls(v, a, provenance or {})

    def view(self, cutoff) -> pd.DataFrame:
        """Values public at the cutoff; everything else is NaN (never forward-filled)."""
        c = to_cutoff(cutoff)
        assert_not_sealed(c, "PIT view")
        mask = self.available_at.le(c).fillna(False)
        return self.values.where(mask)

    def require(self, col: str, dates: Iterable, cutoff) -> None:
        c = to_cutoff(cutoff)
        idx = pd.DatetimeIndex(list(dates))
        av = self.available_at[col].reindex(idx)
        late = av[av.isna() | (av > c)]
        if len(late):
            raise LeakageError(f"{col}: {len(late)} observation(s) not public at {c} (first {late.index[0].date()})")
