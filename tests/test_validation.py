"""Statistical logic and Supported / Contradicted / Insufficient classification."""
import numpy as np
import pandas as pd
import pytest

from causal_rag.config import NY
from causal_rag.validation import stats as st
from causal_rag.validation.edges import CONTRADICTED, INSUFFICIENT, SUPPORTED, classify_edge
from causal_rag.validation.paths import Validator
from conftest import event_data, month_end_cutoffs

CUT = pd.Timestamp("2022-12-30 20:00", tz=NY)


def test_ols_hac_recovers_slope():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(500)
    y = 2.0 * x + rng.standard_normal(500)
    f = st.ols_hac(y, pd.DataFrame({"x": x}), "x", 4)
    assert f["beta"] == pytest.approx(2.0, abs=0.15) and f["p"] < 1e-10 and f["ci95"][0] < 2.0 < f["ci95"][1]


def test_hac_lags_cover_overlap():
    assert st.hac_lags(100, window_len=22, median_spacing=5) >= 5
    assert st.hac_lags(100) >= 1


def test_permutation_p_behaviour():
    rng = np.random.default_rng(2)
    x = rng.standard_normal(200)
    assert st.permutation_p(0.5 * x + rng.standard_normal(200), x, None, 500, 3) < 0.01
    ps = [st.permutation_p(rng.standard_normal(80), rng.standard_normal(80), None, 200, s) for s in range(30)]
    assert 0.2 < np.mean(ps) < 0.8


def test_holm_and_bh():
    p = {"a": 0.01, "b": 0.04, "c": 0.03}
    h = st.holm(p)
    assert h["a"] == pytest.approx(0.03) and h["c"] == pytest.approx(0.06) and h["b"] == pytest.approx(0.06)
    q = st.bh(p)
    assert q["a"] == pytest.approx(0.03) and q["b"] == pytest.approx(0.04)


def test_bootstrap_indirect_recovers_product():
    rng = np.random.default_rng(4)
    x = rng.standard_normal(400)
    m = 1.5 * x + rng.standard_normal(400)
    y = -0.1 * m + rng.normal(0, 0.05, 400)
    r = st.bootstrap_indirect(pd.DataFrame({"x": x, "m": m, "y": y}), "x", "m", "y", [], 300, 5)
    assert r["indirect"] == pytest.approx(-0.15, abs=0.03) and r["ci95"][1] < 0 and abs(r["direct"]) < 0.02


def _r(beta=1.0, p=0.001, n=80, ci90=(0.5, 1.5), placebo_p=0.5, perm=0.001, rob=1.0, wf=1.0, n_wf=20, exp=1, me=None):
    return {"testable": True, "expected_sign": exp, "min_effect": me, "primary": {"beta": beta, "p": p, "n": n, "ci90": list(ci90)},
            "permutation_p": perm, "placebos": {"pre": {"beta": 0.0, "p": placebo_p, "n": n}}, "robustness_sign_share": rob,
            "walkforward_sign_share": wf, "walkforward": [{}] * n_wf}


def test_classification_rules(criteria):
    assert classify_edge(_r(), criteria, 0.002)["classification"] == SUPPORTED
    assert classify_edge(_r(), criteria, 0.08)["classification"] == INSUFFICIENT                  # Holm-adjusted p too large
    assert classify_edge(_r(n=20), criteria, 0.002)["classification"] == INSUFFICIENT             # too few events
    pl = classify_edge(_r(placebo_p=0.01), criteria, 0.002)
    assert pl["classification"] == INSUFFICIENT and "placebos_pass" in pl["reasons"]             # anticipation / leakage signal
    assert classify_edge(_r(rob=0.5), criteria, 0.002)["classification"] == INSUFFICIENT
    assert classify_edge(_r(n_wf=3), criteria, 0.002)["classification"] == INSUFFICIENT           # no stability history yet
    assert classify_edge(_r(beta=-1.0, ci90=(-1.5, -0.5)), criteria, 0.002)["classification"] == CONTRADICTED
    eq = classify_edge(_r(beta=0.01, p=0.8, ci90=(-0.2, 0.2), me=0.5), criteria, 0.9)
    assert eq["classification"] == CONTRADICTED and "no material effect" in eq["reasons"][0]
    assert classify_edge({"testable": False, "reason": "data_unavailable"}, criteria, None)["classification"] == INSUFFICIENT


def test_missing_data_is_never_contradicting(criteria):
    r = classify_edge({"testable": False, "reason": "data_unavailable: no series"}, criteria, None)
    assert r["classification"] == INSUFFICIENT and r["reasons"] == ["data_unavailable: no series"]


def test_planted_effect_is_supported(world_effect, mechanisms, criteria):
    r = Validator(world_effect, mechanisms["mechanisms"], criteria, month_end_cutoffs()).run(CUT)
    m1 = r["mechanisms"]["M1"]
    assert m1["tests"]["M1.E1"]["classification"] == SUPPORTED
    assert m1["tests"]["M1.E2"]["classification"] == SUPPORTED
    assert m1["path_classification"] in (SUPPORTED, INSUFFICIENT)
    assert m1["path_diagnostics"]["mediation"]["indirect"] < 0
    assert r["mechanisms"]["M2"]["tests"]["M2.E1"]["testable"] is False
    assert r["mechanisms"]["M2"]["path_classification"] == INSUFFICIENT
    assert m1["causal_validation"] == "not established"


def test_reversed_hypothesis_is_contradicted(world_effect, mechanisms, criteria):
    r = Validator(world_effect, mechanisms["mechanisms"], criteria, month_end_cutoffs()).run(CUT, {"M1.E1": -1})
    assert r["mechanisms"]["M1"]["tests"]["M1.E1"]["classification"] == CONTRADICTED
    assert r["mechanisms"]["M1"]["path_classification"] == CONTRADICTED


def test_null_effect_is_not_supported(world_null, mechanisms, criteria):
    r = Validator(world_null, mechanisms["mechanisms"], criteria, month_end_cutoffs()).run(CUT)
    assert r["mechanisms"]["M1"]["tests"]["M1.E1"]["classification"] != SUPPORTED
    assert r["mechanisms"]["M3"]["tests"]["M3.E1"]["classification"] != SUPPORTED


def test_holm_family_spans_all_testable_primary_tests(world_effect, mechanisms, criteria):
    r = Validator(world_effect, mechanisms["mechanisms"], criteria, month_end_cutoffs()).run(CUT)
    assert set(r["multiple_testing"]["family"]) == {"M1.E1", "M1.E2", "M1.T", "M2.E2", "M3.E1"}
