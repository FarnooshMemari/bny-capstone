"""Integration tests against the pinned upstreams and real data. Skipped unless `causal-rag bootstrap` has run
(and, for Bloomberg-derived tests, `causal-rag import-bloomberg`)."""
import subprocess
import sys

import pandas as pd
import pytest

from causal_rag.config import NY
from conftest import derived_ready, external_ready

pytestmark = [pytest.mark.external, pytest.mark.skipif(not external_ready(), reason="run `causal-rag bootstrap` first")]


def test_upstream_pins_verified():
    from causal_rag.adapters.protofin import pins, verify_checkout
    r = verify_checkout()
    assert r["protofin_commit"] == pins()["protofin"]["commit"]
    assert r["causetrace_files_verified"] == 7


def test_graph_vintage_excludes_later_papers():
    from causal_rag.adapters.causetrace import vintage, vintage_for_cutoff
    assert vintage_for_cutoff(pd.Timestamp("2019-05-31 20:00", tz=NY)) == 2018
    v = vintage(2018)
    assert v.claims["year"].max() <= 2018 and v.stats["excluded_by_post_vintage_scan"] >= 0
    later = vintage(2021)
    assert later.stats["claims_kept"] >= v.stats["claims_kept"]


def test_registered_mechanism_nodes_exist_in_graph():
    from causal_rag.adapters.causetrace import confirm_mechanism
    from causal_rag.config import load_config
    for mid, mech in load_config("mechanisms_v1.json")["mechanisms"].items():
        r = confirm_mechanism(mech, 2018)
        assert r["all_edges_in_graph"], mid


def test_market_panel_is_point_in_time_and_sealed():
    from causal_rag.data.market import decision_calendar, load_daily_panel
    p = load_daily_panel()
    assert p.values.index.max() < pd.Timestamp("2023-01-01")
    assert (p.available_at["UST10Y"].dropna() > pd.to_datetime(p.available_at["UST10Y"].dropna().index).tz_localize(NY)).all()
    cal = decision_calendar()
    assert cal["2022-12"] == pd.Timestamp("2022-12-30 20:00", tz=NY) and "2023-01" not in cal


@pytest.mark.skipif(not derived_ready(), reason="Bloomberg event table not imported")
def test_bloomberg_events_reproduce_canonical_panel_and_alfred_dates():
    from causal_rag.data import bloomberg
    ev = bloomberg.load_events()
    assert ev["release_date"].max() < pd.Timestamp("2023-01-01")
    chk = bloomberg.check_release_dates(ev)
    assert all(not v["not_in_alfred"] for v in chk.values() if v["checked"])


@pytest.mark.skipif(not derived_ready(), reason="Bloomberg event table not imported")
def test_real_data_estimates_ignore_post_cutoff_data():
    """Same validator, real data: perturbing every value after the cutoff leaves the cutoff's estimates unchanged."""
    import numpy as np
    from causal_rag.pipeline import context as cx
    from causal_rag.validation.events import EventData
    from causal_rag.validation.paths import Validator
    ed = cx.event_data()
    cut = cx.cutoff("2020-06")
    cuts = cx.all_cutoffs_through("2020-06")
    crit = {**cx.criteria(), "edge": {**cx.criteria()["edge"], "permutation_draws": 200}, "path": {**cx.criteria()["path"], "bootstrap_draws": 100}}
    a = Validator(ed, cx.mechanisms()["mechanisms"], crit, cuts).run(cut, inference=False)
    vals = ed.panel.values.copy()
    late = vals.index > cut.tz_localize(None)
    vals.loc[late] = vals.loc[late] * np.random.default_rng(0).uniform(0.5, 1.5, vals.loc[late].shape)
    from causal_rag.data.pit import PITPanel
    ed2 = EventData(PITPanel(vals, ed.panel.available_at), ed.events, ed.variables, ed.fomc_dates, ed.sample_start)
    b = Validator(ed2, cx.mechanisms()["mechanisms"], crit, cuts).run(cut, inference=False)
    for m in a["mechanisms"]:
        for k, t in a["mechanisms"][m]["tests"].items():
            if t.get("testable"):
                assert t["primary"]["beta"] == b["mechanisms"][m]["tests"][k]["primary"]["beta"], k


def test_protofin_ap3_suite_including_oracle_regression():
    """ProtoFin's own AP3 tests at the pinned commit, including the oracle that scores G3b 30/30 through the
    unchanged pipeline: separates software defects from model reasoning failures."""
    from causal_rag.adapters.protofin import checkout_dir
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "native_backtest/tests/test_ap3.py",
                        "native_backtest/tests/test_ap3_run1_fixes.py"], cwd=checkout_dir(), capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]


@pytest.mark.skipif(not derived_ready(), reason="Bloomberg event table not imported")
def test_pipeline_month_with_mock_is_labelled_and_point_in_time():
    from causal_rag.pipeline.historical import run_month
    r = run_month("2019-05", provider="engineering_mock")
    assert r["provenance"]["is_mock"] is True and r["window"] == "development"
    for h in r["hypotheses"]:
        assert h["testing_agent"]["label"].startswith("MOCK") and h["assessment"]["agent_status"] is None
        assert h["kg"]["graph_vintage"] == 2018
        for e in h["empirical_validation"]:
            for edge in e["edges"].values():
                assert edge["classification"] in ("Supported", "Contradicted", "Insufficient")


def test_pipeline_refuses_protected_month():
    from causal_rag.config import SealedWindowError
    from causal_rag.pipeline.historical import run_month
    with pytest.raises(SealedWindowError):
        run_month("2023-01")
