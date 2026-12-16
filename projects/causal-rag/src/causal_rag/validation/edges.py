"""Edge tests: primary estimate, placebos, permutation, robustness, walk-forward stability, classification.

An edge is tested at a cutoff T with only the events complete by T (EventData rows with complete_at <= T).
Classification follows configs/validation_criteria_v1.json. "Supported" means the historical data
show a stable, significant, correctly signed association that survives placebo and robustness checks;
it is never a statement that the edge is causal.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from causal_rag.data.pit import to_cutoff
from causal_rag.validation import stats as st
from causal_rag.validation.events import EventData, control_columns

SUPPORTED, CONTRADICTED, INSUFFICIENT = "Supported", "Contradicted", "Insufficient"
DEV_START = pd.Timestamp("2019-03-01")


def edge_kind(edge: dict) -> str:
    if edge.get("blocked_reason"):
        return "blocked"
    if edge["from"] == "treatment":
        return "treatment"
    return "all_days" if edge.get("sample") == "all_trading_days" else "event_days"


def _fit(df: pd.DataFrame, ed: EventData, use_controls: bool = True, extra: Optional[List[str]] = None) -> Optional[dict]:
    if df is None or len(df) < 8:
        return None
    ctrls = (control_columns(df) if use_controls else []) + list(extra or [])
    X = df[["x", *ctrls]].astype(float)
    X = X.loc[:, (X.std(ddof=0) > 0) | (X.columns == "x")]
    w = df.attrs.get("window", [0, 0])
    lags = st.hac_lags(len(df), w[1] - w[0] + 1, ed.median_spacing(df))
    try:
        return st.ols_hac(df["y"].to_numpy(float), X, "x", lags)
    except (np.linalg.LinAlgError, ValueError):
        return None


def build_samples(ed: EventData, mech: dict, edge: dict, crit: dict) -> Dict[str, pd.DataFrame]:
    """Every sample an edge test needs, built once without a cutoff (filtered by complete_at later)."""
    kind = edge_kind(edge)
    S: Dict[str, pd.DataFrame] = {}
    if kind == "blocked":
        return S
    tr = mech["treatment"]
    inds, ctrl = tr.get("indicators", []), mech.get("same_day_controls", [])
    pw = tuple(crit["primary_window"])
    if kind == "treatment":
        S["primary"] = ed.event_sample(inds, "treatment", edge["to"], pw, ctrl)
        for w in crit["placebo_windows"]:
            S[f"placebo_pre{w}"] = ed.event_sample(inds, "treatment", edge["to"], tuple(w), ctrl)
        for w in crit["robustness_windows"]:
            S[f"rob_window{w}"] = ed.event_sample(inds, "treatment", edge["to"], tuple(w), ctrl)
        S["rob_exclude_fomc"] = ed.event_sample(inds, "treatment", edge["to"], pw, ctrl, exclude_fomc=True)
        for alt in mech.get("alternative_treatments", []):
            S[f"rob_alt_{alt['label']}"] = ed.event_sample(alt["indicators"], "treatment", edge["to"], pw, ctrl)
    elif kind == "event_days":
        S["primary"] = ed.event_sample(inds, edge["from"], edge["to"], pw, ctrl)
        S["primary"]["c_treatment_z"] = S["primary"]["z"]
        S["rob_all_days"] = ed.day_sample(edge["from"], edge["to"])
        S["rob_window[0, 1]"] = ed.event_sample(inds, edge["from"], edge["to"], (0, 1), ctrl)
        S["rob_exclude_fomc"] = ed.event_sample(inds, edge["from"], edge["to"], pw, ctrl, exclude_fomc=True)
        S["placebo_lead1"] = ed.day_sample(edge["from"], edge["to"], lead_x=1)
    else:  # all trading days
        vc = edge.get("controls", [])
        S["primary"] = ed.day_sample(edge["from"], edge["to"], vc)
        S["placebo_lead1"] = ed.day_sample(edge["from"], edge["to"], vc, lead_x=1)
        fomc = S["primary"]["event_day"].isin(ed.td[sorted(p for p in ed._fomc_pos if p < len(ed.td))])
        S["rob_exclude_fomc"] = S["primary"][~fomc].copy()
        S["rob_exclude_fomc"].attrs.update(S["primary"].attrs)
    return S


def _at(df: pd.DataFrame, cutoff) -> pd.DataFrame:
    out = df[df["complete_at"] <= to_cutoff(cutoff)].copy() if len(df) else df
    out.attrs.update(df.attrs)
    return out


def estimate_edge(ed: EventData, mech: dict, edge: dict, crit: dict, cutoff, expected_sign: Optional[int] = None,
                  samples: Optional[Dict[str, pd.DataFrame]] = None, walkforward_cutoffs: Optional[List] = None,
                  inference: bool = True) -> dict:
    exp = int(expected_sign if expected_sign is not None else edge["expected_sign"])
    base = {"edge_id": edge["id"], "from": edge["from"], "to": edge["to"], "expected_sign": exp, "cutoff": str(to_cutoff(cutoff)),
            "kind": edge_kind(edge), "unit": edge.get("unit"), "note": edge.get("note"), "min_effect": edge.get("min_effect")}
    if base["kind"] == "blocked":
        return {**base, "testable": False, "reason": edge["blocked_reason"]}
    S = samples if samples is not None else build_samples(ed, mech, edge, crit)
    prim = _at(S["primary"], cutoff)
    fit = _fit(prim, ed)
    if fit is None:
        return {**base, "testable": False, "reason": f"too few complete observations by the cutoff (n={len(prim)})",
                "n": int(len(prim))}
    out = {**base, "testable": True, "primary": fit, "dropped_missing": S["primary"].attrs.get("dropped_missing", 0),
           "sample_first": str(prim["event_day"].min().date()), "sample_last": str(prim["event_day"].max().date())}
    if not inference:
        return out
    seed = crit["seed"]
    C = prim[control_columns(prim)].to_numpy(float) if control_columns(prim) else None
    out["permutation_p"] = st.permutation_p(prim["y"].to_numpy(float), prim["x"].to_numpy(float), C, crit["edge"]["permutation_draws"], seed)
    out["placebos"] = {}
    for k, df in S.items():
        if k.startswith("placebo"):
            f = _fit(_at(df, cutoff), ed)
            out["placebos"][k] = None if f is None else {"beta": f["beta"], "p": f["p"], "n": f["n"]}
    rob = {}
    for k, df in S.items():
        if k.startswith("rob_"):
            f = _fit(_at(df, cutoff), ed)
            rob[k] = None if f is None else {"beta": f["beta"], "p": f["p"], "n": f["n"], "sign_match": st.sign(f["beta"]) == exp}
    f = _fit(prim, ed, use_controls=False)
    rob["rob_no_controls"] = None if f is None else {"beta": f["beta"], "p": f["p"], "n": f["n"], "sign_match": st.sign(f["beta"]) == exp}
    for name, part in (("rob_subperiod_training", prim[prim["event_day"] < DEV_START]), ("rob_subperiod_development", prim[prim["event_day"] >= DEV_START])):
        part = part.copy()
        part.attrs.update(prim.attrs)
        f = _fit(part, ed) if len(part) >= 12 else None
        rob[name] = None if f is None else {"beta": f["beta"], "p": f["p"], "n": f["n"], "sign_match": st.sign(f["beta"]) == exp}
    out["robustness"] = rob
    usable = [v["sign_match"] for v in rob.values() if v and v["n"] >= 12]
    out["robustness_sign_share"] = st.share(usable)
    # walk-forward stability: primary sign at every earlier monthly cutoff with enough events (<= this cutoff only)
    wf = []
    for c in walkforward_cutoffs or []:
        if to_cutoff(c) > to_cutoff(cutoff):
            continue
        f = _fit(_at(S["primary"], c), ed)
        if f and f["n"] >= crit["edge"]["min_n"]:
            wf.append({"cutoff": str(to_cutoff(c).date()), "beta": f["beta"], "p": f["p"], "n": f["n"], "sign_match": st.sign(f["beta"]) == exp})
    out["walkforward"] = wf
    out["walkforward_sign_share"] = st.share([w["sign_match"] for w in wf])
    return out


def classify_edge(r: dict, crit: dict, p_adj: Optional[float]) -> dict:
    e = crit["edge"]
    if not r.get("testable"):
        return {"classification": INSUFFICIENT, "reasons": [r.get("reason", "not testable")], "criteria": {}}
    f = r["primary"]
    exp = r["expected_sign"]
    sgn = st.sign(f["beta"])
    placebo_ok = all(v is None or not np.isfinite(v["p"]) or v["p"] >= e["placebo_alpha"] for v in r.get("placebos", {}).values())
    wf_ok = (r.get("walkforward_sign_share") is not None and len(r.get("walkforward", [])) >= e["walkforward_min_cutoffs"]
             and r["walkforward_sign_share"] >= e["walkforward_sign_share_min"])
    c = {
        "n_ge_min": f["n"] >= e["min_n"],
        "sign_match": sgn == exp,
        "holm_significant": p_adj is not None and p_adj < e["alpha"],
        "permutation_significant": r.get("permutation_p") is not None and r["permutation_p"] < e["permutation_alpha"],
        "placebos_pass": placebo_ok,
        "robust_sign": r.get("robustness_sign_share") is not None and r["robustness_sign_share"] >= e["robustness_sign_share_min"],
        "walkforward_stable": wf_ok,
    }
    me = r.get("min_effect")
    lo, hi = f["ci90"]
    c["no_material_effect"] = me is not None and -me < lo and hi < me
    if all(c[k] for k in ("n_ge_min", "sign_match", "holm_significant", "permutation_significant", "placebos_pass", "robust_sign", "walkforward_stable")):
        cls = SUPPORTED
    elif c["n_ge_min"] and c["placebos_pass"] and ((sgn == -exp and c["holm_significant"] and c["permutation_significant"]) or c["no_material_effect"]):
        cls = CONTRADICTED
    else:
        cls = INSUFFICIENT
    reasons = [k for k, v in c.items() if not v and k != "no_material_effect"] if cls == INSUFFICIENT else []
    if cls == CONTRADICTED:
        reasons = ["no material effect: 90% CI inside +/- min_effect"] if c["no_material_effect"] else ["significant effect with the opposite sign"]
    return {"classification": cls, "reasons": reasons, "criteria": c, "p_holm": p_adj}
