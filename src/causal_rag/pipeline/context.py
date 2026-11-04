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
