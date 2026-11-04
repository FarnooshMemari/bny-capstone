"""Event-level samples for edge and path tests, built point-in-time.

Day 0 is the first common SPY/IEF/LQD trading day on or after the release date (every release is
before the 16:00 close). A window [a, b] measures a variable from the close of day a-1 to the close
of day b: a level change for yields and spreads, a log return for prices. A missing value is never
filled; the event is dropped and counted.

Each row records `complete_at`: the latest available_at of every value it uses (treatment, window
start and end of every variable). An estimate at cutoff T uses only rows with complete_at <= T, so an
outcome that finished after T cannot enter it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

import numpy as np
import pandas as pd

from causal_rag.data.pit import PITPanel, to_cutoff

ASSET_CALENDAR = ("SPY", "IEF", "LQD")


@dataclass
class EventData:
    panel: PITPanel
    events: pd.DataFrame                      # bloomberg release events (indicator, release_date, z, available_at)
    variables: Dict[str, dict]
    fomc_dates: List[pd.Timestamp] = field(default_factory=list)
    sample_start: str = "2015-02-01"

    def __post_init__(self):
        v = self.panel.values
        self.td = v.index[v[list(ASSET_CALENDAR)].notna().all(axis=1)]
        self.pos = pd.Series(np.arange(len(self.td)), index=self.td)
        self._fomc_pos = set(int(self.td.searchsorted(pd.Timestamp(d))) for d in self.fomc_dates)
        ev = self.events.dropna(subset=["z"]).copy()
        ev = ev[ev["release_date"] >= pd.Timestamp(self.sample_start)]
        ev["pos"] = self.td.searchsorted(ev["release_date"].values)
        ev = ev[ev["pos"] < len(self.td)]
        ev["event_day"] = self.td[ev["pos"].to_numpy()]
        ev["shifted_to_next_trading_day"] = ev["event_day"] != ev["release_date"]
        self.ev = ev.reset_index(drop=True)
        self._same_day = {(int(p), i): z for p, i, z in zip(ev["pos"], ev["indicator"], ev["z"])}

    # ---- window measurement -------------------------------------------------------------------------
    def window(self, var: str, pos: int, a: int, b: int):
        i0, i1 = pos + a - 1, pos + b
        if i0 < 0 or i1 >= len(self.td):
            return None
        d0, d1 = self.td[i0], self.td[i1]
        v0, v1 = self.panel.values.at[d0, var], self.panel.values.at[d1, var]
        if not (np.isfinite(v0) and np.isfinite(v1)):
            return None
        spec = self.variables[var]
        val = (np.log(v1 / v0) if spec["kind"] == "price" else (v1 - v0)) * spec["scale"]
        av = max(self.panel.available_at.at[d0, var], self.panel.available_at.at[d1, var])
        return float(val), av, d1

    def touches_fomc(self, pos: int, a: int, b: int) -> bool:
        return any((pos + k) in self._fomc_pos for k in range(a, b + 1))

    # ---- samples ------------------------------------------------------------------------------------
    def event_sample(self, indicators: Sequence[str], x: str, y: str, window=(0, 0), controls: Sequence[str] = (),
                     var_controls: Sequence[str] = (), mediator: Optional[str] = None, exclude_fomc: bool = False,
                     cutoff=None) -> pd.DataFrame:
        """One row per release of `indicators`. x is "treatment" (the surprise z) or a variable measured over the window."""
        a, b = window
        rows, dropped = [], 0
        ctrl_inds = sorted(set(controls) | (set(indicators) if len(indicators) > 1 else set()))
        for r in self.ev[self.ev["indicator"].isin(indicators)].itertuples():
            pos = int(r.pos)
            if exclude_fomc and self.touches_fomc(pos, a, b):
                continue
            row = {"event_day": r.event_day, "indicator": r.indicator, "z": float(r.z)}
            avs = [r.available_at]
            ok = True
            for name, var in (("x", None if x == "treatment" else x), ("y", y), ("m", mediator)) + tuple((f"v_{c}", c) for c in var_controls):
                if var is None:
                    continue
                w = self.window(var, pos, a, b)
                if w is None:
                    ok = False
                    break
                row[name], av, end = w
                avs.append(av)
            if not ok:
                dropped += 1
                continue
            if x == "treatment":
                row["x"] = row["z"]
            for c in ctrl_inds:
                row[f"c_{c}"] = 0.0 if c == r.indicator else float(self._same_day.get((pos, c), 0.0))
            row["complete_at"] = max(avs)
            rows.append(row)
        df = pd.DataFrame(rows)
        if cutoff is not None and len(df):
            df = df[df["complete_at"] <= to_cutoff(cutoff)]
        df.attrs.update({"dropped_missing": dropped, "window": list(window), "indicators": list(indicators)})
        return self._drop_constant_controls(df)

    def day_sample(self, x: str, y: str, var_controls: Sequence[str] = (), lead_x: int = 0, cutoff=None) -> pd.DataFrame:
        """Every common trading day from sample_start: daily change in x (optionally led by lead_x days) and in y."""
        start = int(self.td.searchsorted(pd.Timestamp(self.sample_start)))
        rows, dropped = [], 0
        for pos in range(max(start, 1), len(self.td) - max(lead_x, 0)):
            wy = self.window(y, pos, 0, 0)
            wx = self.window(x, pos + lead_x, 0, 0)
            wc = [self.window(c, pos, 0, 0) for c in var_controls]
            if wy is None or wx is None or any(w is None for w in wc):
                dropped += 1
                continue
            row = {"event_day": self.td[pos], "x": wx[0], "y": wy[0], "complete_at": max([wy[1], wx[1], *[w[1] for w in wc]])}
            for c, w in zip(var_controls, wc):
                row[f"v_{c}"] = w[0]
            rows.append(row)
        df = pd.DataFrame(rows)
        if cutoff is not None and len(df):
            df = df[df["complete_at"] <= to_cutoff(cutoff)]
        df.attrs.update({"dropped_missing": dropped, "window": [0, 0], "all_days": True})
        return df

    @staticmethod
    def _drop_constant_controls(df: pd.DataFrame) -> pd.DataFrame:
        drop = [c for c in df.columns if c.startswith("c_") and df[c].abs().sum() == 0]
        attrs = dict(df.attrs)
        df = df.drop(columns=drop)
        df.attrs.update(attrs)
        return df

    def median_spacing(self, df: pd.DataFrame) -> float:
        if len(df) < 2:
            return 1.0
        p = np.sort(self.pos.reindex(pd.DatetimeIndex(df["event_day"])).to_numpy())
        gaps = np.diff(p)
        gaps = gaps[gaps > 0]
        return float(np.median(gaps)) if len(gaps) else 1.0


def control_columns(df: pd.DataFrame) -> List[str]:
    return [c for c in df.columns if c.startswith("c_") or c.startswith("v_")]
