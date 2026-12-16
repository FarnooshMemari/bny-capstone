"""Synthetic point-in-time world for unit tests (no external or restricted data needed)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from causal_rag.config import NY
from causal_rag.data.pit import PITPanel
from causal_rag.validation.events import EventData

ROOT = Path(__file__).resolve().parents[1]
INDICATORS = ["cpi", "core_cpi", "ppi", "nfp", "ahe", "retail_sales", "industrial_production", "ism_manufacturing"]
RELEASE_DAY = {"cpi": 12, "core_cpi": 12, "ppi": 14, "nfp": 5, "ahe": 5, "retail_sales": 15, "industrial_production": 16, "ism_manufacturing": 1}


def load_json(name):
    return json.loads((ROOT / "configs" / name).read_text())


def make_world(cpi_on_yield=1.5, growth_on_spy=0.0, spread_on_lqd=-0.06, seed=7, start="2014-01-01", end="2022-12-31"):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    n = len(days)
    # releases: one per indicator per month, on the first business day >= the nominal day
    rows = []
    for m in pd.period_range(start, end, freq="M"):
        for ind in INDICATORS:
            d = days[days.searchsorted(pd.Timestamp(m.year, m.month, RELEASE_DAY[ind]))]
            rows.append({"indicator": ind, "release_date": d, "z": float(rng.standard_normal()),
                         "available_at": pd.Timestamp(d.year, d.month, d.day, 8, 30, tz=NY)})
    ev = pd.DataFrame(rows)
    ev.loc[ev.indicator == "core_cpi", "z"] = 0.8 * ev.loc[ev.indicator == "cpi", "z"].to_numpy() + 0.6 * rng.standard_normal((ev.indicator == "core_cpi").sum())
    pos = {d: i for i, d in enumerate(days)}
    dy = rng.normal(0, 5.0, n)                       # bp
    dspread = rng.normal(0, 2.0, n)
    spy = rng.normal(0.03, 1.0, n)
    for r in ev.itertuples():
        i = pos[r.release_date]
        if r.indicator == "cpi":
            dy[i] += cpi_on_yield * r.z
        if r.indicator in ("nfp", "retail_sales", "industrial_production", "ism_manufacturing"):
            spy[i] += growth_on_spy * r.z
    ief = -0.08 * dy + rng.normal(0, 0.05, n)
    lqd = -0.07 * dy + spread_on_lqd * dspread + rng.normal(0, 0.08, n)
    lvl = lambda base, ch, s: base + np.cumsum(ch) / s
    px = lambda r: 100 * np.exp(np.cumsum(r) / 100)
    vals = {"SPY": px(spy), "IEF": px(ief), "LQD": px(lqd), "UST10Y": lvl(2.0, dy, 100), "UST2Y": lvl(1.0, 0.6 * dy + rng.normal(0, 3, n), 100),
            "IG_SPREAD": lvl(2.0, dspread, 100), "VIX": lvl(15, rng.normal(0, 1, n), 1)}
    nxt = days.shift(1, freq="B")
    frames = {}
    for k, v in vals.items():
        if k in ("SPY", "IEF", "LQD"):
            av = (days + pd.Timedelta(hours=16)).tz_localize(NY)
        elif k == "VIX":
            av = (days + pd.Timedelta(hours=17)).tz_localize(NY)
        else:
            av = (nxt + pd.Timedelta(hours=18)).tz_localize(NY)
        frames[k] = pd.DataFrame({"date": days, "value": v, "available_at": av})
    panel = PITPanel.from_series(frames)
    fomc = [days[days.searchsorted(pd.Timestamp(m.year, m.month, 20))] for m in pd.period_range(start, end, freq="M") if m.month % 2 == 0]
    return panel, ev, fomc


@pytest.fixture(scope="session")
def mechanisms():
    return load_json("mechanisms_v1.json")


@pytest.fixture(scope="session")
def criteria():
    c = load_json("validation_criteria_v1.json")
    c = json.loads(json.dumps(c))
    c["edge"]["permutation_draws"] = 400        # speed; the registered value is used in real runs
    c["path"]["bootstrap_draws"] = 300
    return c


def event_data(**kw) -> EventData:
    panel, ev, fomc = make_world(**kw)
    return EventData(panel=panel, events=ev, variables=load_json("mechanisms_v1.json")["variables"], fomc_dates=fomc, sample_start="2015-02-01")


@pytest.fixture(scope="session")
def world_effect():
    return event_data(cpi_on_yield=4.0, growth_on_spy=0.4)


@pytest.fixture(scope="session")
def world_null():
    return event_data(cpi_on_yield=0.0, growth_on_spy=0.0, seed=11)


def month_end_cutoffs(start="2015-02", end="2022-12"):
    out = []
    for m in pd.period_range(start, end, freq="M"):
        d = pd.bdate_range(m.start_time, m.end_time)[-1]
        out.append(pd.Timestamp(d.year, d.month, d.day, 20, tz=NY))
    return out


def external_ready() -> bool:
    try:
        from causal_rag.adapters.protofin import available
        return available()
    except Exception:
        return False


def derived_ready() -> bool:
    from causal_rag.data.bloomberg import EVENTS_FILE
    return EVENTS_FILE.exists()
