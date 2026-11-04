"""Path tests and the validation suite for all registered mechanisms at one cutoff.

A path is assessed from its edges, its total effect, the indirect (product-of-coefficients) effect with a
bootstrap CI, temporal ordering of the timestamps, and competing explanations (a rival mediator, a
risk-off control). Same-day mediator and outcome are both measured at the close, so their ordering is
not identified by timing: mediation here is a decomposition consistent with the path, not proof of it.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from causal_rag import audit
from causal_rag.config import NY
from causal_rag.data.pit import to_cutoff
from causal_rag.validation import stats as st
from causal_rag.validation.edges import CONTRADICTED, INSUFFICIENT, SUPPORTED, _at, _fit, build_samples, classify_edge, estimate_edge
from causal_rag.validation.events import EventData, control_columns

INTERPRETATION = ("Empirical association in historical data under the stated criteria. Not a causal identification: "
                  "statistical significance, mediation and literature citations do not establish causation.")


def _tests(mech: dict) -> List[dict]:
    t = list(mech["edges"])
    if mech.get("total"):
        t.append({"id": f"{mech_id_prefix(mech)}.T", **mech["total"]})
    return t


def mech_id_prefix(mech: dict) -> str:
    return mech["edges"][0]["id"].split(".")[0]


class Validator:
    """Builds every sample once; estimates and classifies at any cutoff without rebuilding."""

    def __init__(self, ed: EventData, mechanisms: Dict[str, dict], crit: dict, walkforward_cutoffs: Optional[List] = None):
        self.ed, self.mechs, self.crit = ed, mechanisms, crit
        self.wf = walkforward_cutoffs or []
        self.samples = {(m, t["id"]): build_samples(ed, mech, t, crit) for m, mech in mechanisms.items() for t in _tests(mech)}
        self._mediation = {}
        for m, mech in mechanisms.items():
            if mech.get("total") and len(mech["edges"]) == 2 and all(not e.get("blocked_reason") for e in mech["edges"]):
                med, out = mech["edges"][0]["to"], mech["total"]["to"]
                tr = mech["treatment"]
                self._mediation[m] = {"primary": ed.event_sample(tr["indicators"], "treatment", out, tuple(crit["primary_window"]),
                                                                 mech.get("same_day_controls", []), mediator=med)}
                for rival in mech.get("rival_mediators", ["UST2Y"]):
                    self._mediation[m][f"rival_{rival}"] = ed.event_sample(tr["indicators"], "treatment", out, tuple(crit["primary_window"]),
                                                                          mech.get("same_day_controls", []), mediator=rival)
                self._mediation[m]["riskoff"] = ed.event_sample(tr["indicators"], "treatment", out, tuple(crit["primary_window"]),
                                                                mech.get("same_day_controls", []), var_controls=["VIX"])

    def run(self, cutoff, expected_signs: Optional[Dict[str, int]] = None, inference: bool = True) -> dict:
        expected_signs = expected_signs or {}
        raw = {}
        for m, mech in self.mechs.items():
            for t in _tests(mech):
                raw[t["id"]] = estimate_edge(self.ed, mech, t, self.crit, cutoff, expected_signs.get(t["id"]),
                                             self.samples[(m, t["id"])], self.wf, inference)
        family = {k: r["primary"]["p"] for k, r in raw.items() if r.get("testable")}
        adj = st.holm(family)
        out = {"cutoff": str(to_cutoff(cutoff)), "multiple_testing": {"method": "holm", "family": sorted(family), "p_adjusted": adj,
                                                                       "bh_q": st.bh(family)},
               "interpretation": INTERPRETATION, "mechanisms": {}}
        for m, mech in self.mechs.items():
            tests = {}
            for t in _tests(mech):
                r = raw[t["id"]]
                tests[t["id"]] = {**r, **(classify_edge(r, self.crit, adj.get(t["id"])) if inference else {})}
            out["mechanisms"][m] = {"label": mech["label"], "trigger": mech["trigger"], "asset": mech["asset"],
                                    "treatment_definition": mech["treatment"]["definition"], "tests": tests,
                                    **(self._path(m, mech, tests, cutoff) if inference else {})}
        self._log(out, cutoff, expected_signs, inference)
        return out

    def _log(self, out: dict, cutoff, expected_signs: dict, inference: bool) -> None:
        """Read-only trace of every estimate (validation.jsonl); a no-op without an active run."""
        if audit.current() is None:
            return
        c = to_cutoff(cutoff)
        for m, M in out["mechanisms"].items():
            for k, t in M["tests"].items():
                full = self.samples[(m, k)].get("primary")
                n_total = 0 if full is None else int(len(full))
                n_cut = 0 if full is None or not len(full) else int((full["complete_at"] <= c).sum())
                f = t.get("primary") or {}
                audit.log("validation", "edge_test", "estimate", "ok" if t.get("testable") else "untestable", cutoff=out["cutoff"], mechanism_id=m, test_id=k,
                          expected_sign=t["expected_sign"], sign_override=k in expected_signs, inference=inference,
                          pit={"rows_built": n_total, "rows_complete_by_cutoff": n_cut, "rows_excluded_after_cutoff": n_total - n_cut,
                               "dropped_missing": t.get("dropped_missing")},
                          beta=f.get("beta"), se_hac=f.get("se"), t=f.get("t"), p=f.get("p"), ci95=f.get("ci95"), ci90=f.get("ci90"), n=f.get("n"),
                          hac_lags=f.get("hac_lags"), controls=f.get("controls"), p_holm=t.get("p_holm"), permutation_p=t.get("permutation_p"),
                          placebos=t.get("placebos"), robustness=t.get("robustness"), robustness_sign_share=t.get("robustness_sign_share"),
                          walkforward={"n_cutoffs": len(t.get("walkforward") or []), "sign_share": t.get("walkforward_sign_share"),
                                       "significant_share": (sum(w["p"] < 0.05 for w in t["walkforward"]) / len(t["walkforward"])) if t.get("walkforward") else None},
                          classification=t.get("classification"), reasons=t.get("reasons") or ([t["reason"]] if t.get("reason") else []), criteria=t.get("criteria"))
            if inference:
                d = M.get("path_diagnostics", {})
                audit.log("validation", "path_test", "classification", cutoff=out["cutoff"], mechanism_id=m, path_classification=M["path_classification"],
                          path_reasons=M["path_reasons"], mediation=d.get("mediation"), competing={k2: v for k2, v in d.items() if k2.startswith("competing")},
                          temporal_order=d.get("temporal_order"), multiple_testing=out["multiple_testing"])

    def _path(self, m: str, mech: dict, tests: dict, cutoff) -> dict:
        edges = [tests[e["id"]] for e in mech["edges"]]
        total = tests.get(f"{m}.T")
        diag: Dict[str, object] = {}
        if m in self._mediation:
            crit = self.crit
            S = {k: _at(v, cutoff) for k, v in self._mediation[m].items()}
            prim = S["primary"]
            ctrls = control_columns(prim)
            diag["mediation"] = st.bootstrap_indirect(prim, "x", "m", "y", ctrls, crit["path"]["bootstrap_draws"], crit["seed"], crit["path"]["bootstrap_ci"])
            for k, df in S.items():
                if k.startswith("rival_") and len(df) >= 12:
                    diag[f"competing_mediator_{k[6:]}"] = st.bootstrap_indirect(df, "x", "m", "y", control_columns(df), crit["path"]["bootstrap_draws"], crit["seed"])
            ro = S["riskoff"]
            with_vix = _fit(ro, self.ed)
            without = _fit(ro, self.ed, use_controls=False, extra=[c for c in control_columns(ro) if c.startswith("c_")])
            if with_vix and without:
                diag["competing_riskoff_vix_control"] = {"beta_without_vix": without["beta"], "beta_with_vix": with_vix["beta"],
                                                         "p_with_vix": with_vix["p"], "note": "VIX change is post-treatment: a diagnostic, not a control for identification"}
            t16 = pd.to_datetime(prim["event_day"]).dt.tz_localize(NY) + pd.Timedelta(hours=16)
            treat_av = self.ed.ev.set_index(["event_day", "indicator"])["available_at"]
            avs = [treat_av.get((d, i)) for d, i in zip(prim["event_day"], prim["indicator"])]
            avs = [a.iloc[0] if isinstance(a, pd.Series) else a for a in avs]
            diag["temporal_order"] = {"treatment_before_close_all_events": bool(all(a < c for a, c in zip(avs, t16))),
                                      "mediator_vs_outcome": "simultaneous (both at the close): ordering not identified by timing"}
        classes = [e.get("classification") for e in edges]
        reasons = []
        if any(c == CONTRADICTED for c in classes) or (total and total.get("classification") == CONTRADICTED and total["criteria"].get("sign_match") is False):
            status = CONTRADICTED
            reasons.append("an edge is contradicted, or the total effect is significant with the opposite sign")
        elif all(c == SUPPORTED for c in classes) and (total is None or (total["criteria"].get("sign_match") and total["criteria"].get("holm_significant"))):
            med = diag.get("mediation")
            exp_ind = int(np.prod([e["expected_sign"] for e in edges]))
            med_ok = med is None or (st.sign(med["ci95"][0]) == exp_ind and st.sign(med["ci95"][1]) == exp_ind)
            order_ok = diag.get("temporal_order", {}).get("treatment_before_close_all_events", True)
            status = SUPPORTED if (med_ok and order_ok) else INSUFFICIENT
            if not med_ok:
                reasons.append("indirect-effect CI includes 0 or has the wrong sign")
            if not order_ok:
                reasons.append("temporal ordering not satisfied")
        else:
            status = INSUFFICIENT
            reasons += [f"{e['edge_id']}: {e.get('classification')} ({', '.join(e.get('reasons', []))})" for e in edges if e.get("classification") != SUPPORTED]
            if total and not (total["criteria"].get("sign_match") and total["criteria"].get("holm_significant")):
                reasons.append(f"{total['edge_id']}: total effect not significant with the hypothesised sign")
        return {"path_classification": status, "path_reasons": reasons, "path_diagnostics": diag,
                "causal_validation": "not established"}
