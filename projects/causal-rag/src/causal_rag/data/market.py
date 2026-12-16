"""Daily market and rate series from ProtoFin's pinned, hash-verified inputs (loaders reused unchanged).

| Variable  | Definition                                                                 | Source (ProtoFin pin)            | available_at            |
|-----------|----------------------------------------------------------------------------|----------------------------------|-------------------------|
| SPY/IEF/LQD | distribution-adjusted close, spliced pre-2018 / 2018+ segments           | stage2_run_spec_dev_v4 prices    | close day 16:00 ET      |
| UST10Y    | 10-year Treasury CMT yield, percent (FRED DGS10)                           | ap3 mediator manifest v2 + ALFRED | next fed. bus. day 18:00 ET, or first ALFRED vintage |
| UST2Y     | 2-year Treasury CMT yield, percent (FRED DGS2)                             | same                              | same                    |
| IG_SPREAD | PROXY: Moody's Baa yield minus 10y Treasury, pp (FRED BAA10Y); not IG OAS  | same                              | same                    |
| VIX       | CBOE VIX daily close, index points                                         | ap3 mediator manifest v2          | close day 17:00 ET      |

Revisions: the first-published value of each observation is used (the value a researcher saw then).
Adjusted closes are back-adjusted for later distributions; a daily return uses only that day's
price and distribution, so the return itself is point-in-time.
"""
from __future__ import annotations

import json
from functools import lru_cache

import pandas as pd

from causal_rag.adapters.protofin import checkout_dir, protofin, stage2
from causal_rag.config import NY, sealed_from
from causal_rag.data.pit import PITPanel

ASSETS = ("SPY", "IEF", "LQD")
RATES = ("UST10Y", "UST2Y", "IG_SPREAD", "VIX")
RUN_SPEC = "stage2/scoring/stage2_run_spec_dev_v4.json"


def _first_published(frame: pd.DataFrame) -> pd.DataFrame:
    f = frame.sort_values(["date", "available_at"], kind="mergesort")
    return f.drop_duplicates("date", keep="first")[["date", "value", "available_at"]]


@lru_cache(maxsize=1)
def load_prices() -> dict:
    s2 = stage2()
    d = checkout_dir()
    spec = json.loads((d / RUN_SPEC).read_text())
    out, prov = {}, {}
    for a in ASSETS:
        segs = []
        for seg in spec["prices"][a].get("segments", [spec["prices"][a]]):
            seg = dict(seg)
            p = d / seg["path"]
            got = s2.sha256_file(p)
            if seg.get("expected_sha256") and got != seg["expected_sha256"]:
                raise ValueError(f"{p} SHA-256 {got} != pinned {seg['expected_sha256']}")
            seg["path"] = str(p)
            segs.append(seg)
        out[a] = s2.load_asset_prices(a, {"segments": segs})
        prov[a] = {"source": RUN_SPEC, "segments": [{"path": str(s["path"]).split("protofin/")[-1], "sha256": s.get("expected_sha256")} for s in segs],
                   "definition": f"{a} distribution-adjusted close (ProtoFin stage2 splice)"}
    return {"prices": out, "provenance": prov}


@lru_cache(maxsize=1)
def load_daily_panel() -> PITPanel:
    pf = protofin()
    md = pf.mediator_data
    frames, prov = {}, {}
    pr = load_prices()
    for a, s in pr["prices"].items():
        s = s[s.index < sealed_from()]
        idx = pd.DatetimeIndex(s.index).normalize()
        frames[a] = pd.DataFrame({"date": idx, "value": s.to_numpy(float),
                                  "available_at": (idx + pd.Timedelta(hours=16)).tz_localize(NY)})
        prov[a] = pr["provenance"][a]
    labels = md.labels("v2")
    for name in RATES:
        frames[name] = _first_published(md.load_series(name, "v2"))
        spec = md.INVENTORIES["v2"][name]
        prov[name] = {"definition": labels.get(name), "status": spec.get("status"), "sha256": spec.get("sha256"),
                      "alfred_checked": bool(spec.get("alfred")), "revision_policy": "first-published value"}
    return PITPanel.from_series(frames, prov)


def decision_calendar() -> dict:
    """Decision day per month: last common SPY/IEF/LQD trading day (ProtoFin stage2 rule); cutoff 20:00 ET."""
    s2 = stage2()
    prices = load_prices()["prices"]
    common = s2.common_trading_calendar(prices)
    common = common[common < sealed_from()]
    cal = s2.build_decision_calendar(common)
    return {str(m): pd.Timestamp(day.year, day.month, day.day, 20, tz=NY) for m, day in cal.items()}
