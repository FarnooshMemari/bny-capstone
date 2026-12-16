"""Shared, cached historical context: PIT data, release events, FOMC dates, decision calendar, validator."""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from causal_rag.adapters.protofin import protofin
from causal_rag.config import load_config, protocol, window_months
from causal_rag.data import bloomberg, market
from causal_rag.validation.events import EventData
from causal_rag.validation.paths import Validator


def criteria() -> dict:
    return load_config("validation_criteria_v1.json")


def mechanisms() -> dict:
    return load_config("mechanisms_v1.json")


@lru_cache(maxsize=1)
def event_data() -> EventData:
    fomc = protofin().fomc_calendar.load_dates()
    return EventData(panel=market.load_daily_panel(), events=bloomberg.load_events(), variables=mechanisms()["variables"],
                     fomc_dates=[pd.Timestamp(d) for d in fomc], sample_start=criteria()["sample_start"])


@lru_cache(maxsize=1)
def calendar() -> dict:
    return market.decision_calendar()


def cutoff(month: str) -> pd.Timestamp:
    return calendar()[month]


def cutoffs(window: str) -> list:
    cal = calendar()
    return [cal[m] for m in window_months(window) if m in cal]


def all_cutoffs_through(month: str) -> list:
    cal = calendar()
    w = protocol()["windows"]
    return [cal[m] for m in sorted(cal) if w["training"]["start"] <= m <= month]


@lru_cache(maxsize=1)
def validator() -> Validator:
    dev_end = protocol()["windows"]["development"]["end"]
    return Validator(event_data(), mechanisms()["mechanisms"], criteria(), all_cutoffs_through(dev_end))


def log_provenance() -> None:
    """Data ingestion trace: pins, per-series hashes and coverage, sealed truncation, Bloomberg checks (counts only)."""
    import json as _json

    from causal_rag import audit
    from causal_rag.adapters.protofin import verify_checkout
    from causal_rag.config import DERIVED, sealed_from
    if audit.current() is None:
        return
    with audit.stage("data", "verify_upstreams"):
        audit.log("pipeline", "data", "upstream_pins", **verify_checkout())
    with audit.stage("data", "load_panel"):
        p = market.load_daily_panel()
    for col in p.values.columns:
        s = p.values[col].dropna()
        audit.log("pipeline", "data", "series", series=col, rows=int(len(s)), first=str(s.index.min().date()), last=str(s.index.max().date()),
                  sealed_from=str(sealed_from().date()), last_before_seal=bool(s.index.max() < sealed_from()),
                  available_at_lag_median_h=float(((p.available_at[col].dropna() - p.available_at[col].dropna().index.tz_localize("America/New_York"))
                                                    .dt.total_seconds() / 3600).median()), provenance=p.provenance.get(col))
    summ = DERIVED / "bloomberg_events_summary.json"
    if summ.exists():
        s = _json.loads(summ.read_text())
        ev = bloomberg.load_events()
        audit.log("pipeline", "data", "bloomberg_events", workbook_sha256=s["workbook_sha256"], events_sha256=s["events_sha256"], panel_check=s["panel_check"],
                  coverage=s["coverage"], rows_before_seal=int(len(ev)), note="counts and hashes only; no Bloomberg values are logged")
    else:
        audit.log("pipeline", "data", "bloomberg_events", "missing", note="run `causal-rag import-bloomberg`")
