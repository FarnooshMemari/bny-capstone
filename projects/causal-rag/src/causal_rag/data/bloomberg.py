"""Bloomberg macro release events (restricted input, never committed).

Reads the team's local copy of the Bloomberg workbook, verifies its SHA-256 against the pin (the exact
file that built ProtoFin's canonical panel), and builds one row per release:

    indicator, release_date, actual, consensus_median, surprise = actual - median,
    z = (surprise - mean of the prior 12 surprises) / their sample SD   (ProtoFin notebook rule, prior data only)

It then reproduces ProtoFin's canonical monthly panel (mean of same-month z) as a hard check, so the
event table and the panel provably share one definition. Output goes to external/derived/ (git-ignored).

Release times are not in the workbook (dates only). The standard published times are used:
08:30 ET for BLS releases and Census retail sales, 09:15 ET for Fed G.17, 10:00 ET for ISM. Every one
is before the 16:00 close used by the daily event window and the 20:00 decision cutoff.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import statistics
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from causal_rag.adapters.protofin import checkout_dir, pins
from causal_rag.config import DERIVED, NY, ROOT, truncate_sealed

SHEETS = {   # ProtoFin build_model_ready_panels.ipynb sheet_cfg, verbatim
    "nfp": ("nfp_release_raw", "2000-01-07"),
    "retail_sales": ("retail_sales_release_raw", "2001-06-13"),
    "industrial_production": ("industrial_production_release_r", "2000-01-14"),
    "ism_manufacturing": ("ism_manufacturing_release", "2000-01-03"),
    "cpi": ("cpi_release_raw", "2000-01-14"),
    "core_cpi": ("core_cpi_release_raw", "2000-01-14"),
    "ppi": ("ppi_release_raw", "2014-02-19"),
    "ahe": ("ahe_release_raw", "2010-02-05"),
}
RELEASE_TIME_ET = {"nfp": "08:30", "ahe": "08:30", "cpi": "08:30", "core_cpi": "08:30", "ppi": "08:30",
                   "retail_sales": "08:30", "industrial_production": "09:15", "ism_manufacturing": "10:00"}
BLOOMBERG_FIELDS = {"actual": "ACTUAL_RELEASE", "consensus": "BN_SURVEY_MEDIAN (Bloomberg survey median)"}
EVENTS_FILE = DERIVED / "bloomberg_release_events.parquet"
PANEL = "stage2/data/model_scoring_panel_E4_meanrule.csv"


class BloombergInputError(RuntimeError):
    pass


def workbook_path() -> Path:
    env = pins()["bloomberg_workbook"]["env_var"]
    p = os.environ.get(env)
    if not p:
        raise BloombergInputError(f"set {env} to the local path of {pins()['bloomberg_workbook']['file']} (team SharePoint; never commit it)")
    return Path(p).expanduser()


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _isnum(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _excel_date(v):
    if isinstance(v, datetime):
        return v
    if isinstance(v, (int, float)):
        return datetime(1899, 12, 30) + timedelta(days=float(v))
    if isinstance(v, str) and v and not v.startswith("#"):
        try:
            return datetime.fromisoformat(v.replace("Z", ""))
        except ValueError:
            return None
    return None


def read_events(path: Path) -> pd.DataFrame:
    import openpyxl
    want = pins()["bloomberg_workbook"]["sha256"]
    got = _sha(path)
    if got != want:
        raise BloombergInputError(f"{path}: SHA-256 {got} != pinned {want}")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = []
    for ind, (sheet, first_date) in SHEETS.items():
        obs = []
        for k, r in enumerate(wb[sheet].iter_rows(min_row=2, max_row=400, values_only=True), start=2):
            if len(r) < 3 or not _isnum(r[1]) or not _isnum(r[2]):
                continue
            dt = _excel_date(r[0])
            if dt is None and k == 2:     # first Bloomberg array-formula date is cached as #NAME? (notebook rule)
                dt = datetime.fromisoformat(first_date)
            if dt is None:
                continue
            obs.append((dt, float(r[1]), float(r[2])))
        obs.sort(key=lambda x: x[0])
        for i, (dt, act, med) in enumerate(obs):
            s = act - med
            z = None
            if i >= 12:
                prev = [o[1] - o[2] for o in obs[i - 12:i]]
                sd = statistics.stdev(prev)
                z = None if sd == 0 else (s - statistics.mean(prev)) / sd
            hh, mm = map(int, RELEASE_TIME_ET[ind].split(":"))
            rows.append({"indicator": ind, "release_date": pd.Timestamp(dt).normalize(), "actual": act, "consensus_median": med,
                         "surprise": s, "z": z, "available_at": pd.Timestamp(dt.year, dt.month, dt.day, hh, mm, tz=NY)})
    return pd.DataFrame(rows).sort_values(["release_date", "indicator"]).reset_index(drop=True)


def reproduce_panel(events: pd.DataFrame) -> dict:
    """Hard check: the monthly mean of z by release month must equal ProtoFin's canonical panel."""
    panel = pd.read_csv(checkout_dir() / PANEL)
    ev = events.dropna(subset=["z"]).copy()
    ev["month"] = ev["release_date"].dt.strftime("%Y-%m")
    mean = ev.groupby(["month", "indicator"])["z"].mean().unstack()
    worst, compared, missing_mismatch = 0.0, 0, 0
    for ind in SHEETS:
        col = f"{ind}_z"
        for _, row in panel.iterrows():
            a = row[col]
            b = mean[ind].get(row["month"]) if ind in mean else None
            if pd.isna(a) != (b is None or pd.isna(b)):
                missing_mismatch += 1
                continue
            if not pd.isna(a):
                compared += 1
                worst = max(worst, abs(float(a) - float(b)))
    ok = missing_mismatch == 0 and worst < 1e-9
    return {"panel": PANEL, "cells_compared": compared, "max_abs_diff": worst, "missingness_mismatches": missing_mismatch, "reproduced": ok}


def build(path: Path | None = None) -> dict:
    path = path or workbook_path()
    events = read_events(path)
    check = reproduce_panel(events)
    if not check["reproduced"]:
        raise BloombergInputError(f"event table does not reproduce the canonical panel: {check}")
    DERIVED.mkdir(parents=True, exist_ok=True)
    events.to_parquet(EVENTS_FILE, index=False)
    summary = {"workbook_sha256": _sha(path), "events_file": str(EVENTS_FILE.relative_to(ROOT)), "events_sha256": _sha(EVENTS_FILE),
               "panel_check": check, "fields": BLOOMBERG_FIELDS, "release_time_et": RELEASE_TIME_ET,
               "coverage": {ind: {"first": str(g["release_date"].min().date()), "last": str(g["release_date"].max().date()), "releases": int(len(g)),
                                  "with_z": int(g["z"].notna().sum())} for ind, g in events.groupby("indicator")}}
    (DERIVED / "bloomberg_events_summary.json").write_text(json.dumps(summary, indent=1))
    return summary


def load_events() -> pd.DataFrame:
    if not EVENTS_FILE.exists():
        raise BloombergInputError(f"{EVENTS_FILE} missing: run `causal-rag import-bloomberg` (needs the restricted workbook)")
    ev = pd.read_parquet(EVENTS_FILE)
    ev["available_at"] = pd.to_datetime(ev["available_at"]).dt.tz_convert(NY)
    return truncate_sealed(ev, "release_date").reset_index(drop=True)


ALFRED_FAMILY = {"cpi": "bls_cpi", "core_cpi": "bls_cpi", "nfp": "bls_employment_situation", "ahe": "bls_employment_situation",
                 "ppi": "bls_ppi", "retail_sales": "census_advance_retail_sales", "industrial_production": "fed_g17_industrial_production"}


def check_release_dates(events: pd.DataFrame | None = None) -> dict:
    """Independent check: every Bloomberg release date in the ALFRED window must be an ALFRED vintage date of the
    headline series (ProtoFin's committed record). ISM has no ALFRED record and is reported as unchecked."""
    events = load_events() if events is None else events
    rec = json.loads((checkout_dir() / "native_backtest/data/ap3_corpus/alfred_release_vintages_v1.json").read_text())
    lo, hi = (pd.Timestamp(x) for x in rec["window"])
    out = {}
    for ind, g in events.groupby("indicator"):
        fam = ALFRED_FAMILY.get(ind)
        if fam is None:
            out[ind] = {"checked": False, "reason": "no ALFRED vintage record for this release"}
            continue
        vint = set(pd.to_datetime(rec["families"][fam]["vintage_dates"]))
        dates = g["release_date"][(g["release_date"] >= lo) & (g["release_date"] <= hi)]
        miss = sorted(str(d.date()) for d in dates if d not in vint)
        out[ind] = {"checked": True, "alfred_series": rec["families"][fam]["series"], "n": int(len(dates)), "not_in_alfred": miss}
    return out
