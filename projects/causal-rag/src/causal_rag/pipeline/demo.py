"""Reproducible Phase 1 demonstration on development-period data only.

Records, for each component, whether it executed and what it returned. Mock agent output is labelled and
never reported as a finding. The protected window is never opened.
"""
from __future__ import annotations

import json
import logging
import subprocess
import sys
import time
import traceback
from typing import Callable, Dict, List

import pandas as pd

from causal_rag import audit
from causal_rag.adapters import causetrace, protofin as pf_adapter
from causal_rag.config import OUTPUTS, protocol
from causal_rag.data import bloomberg
from causal_rag.pipeline import context as cx

log = logging.getLogger(__name__)


def walkforward_table(months: List[str]) -> pd.DataFrame:
    """Primary estimates at every monthly cutoff (no permutation/bootstrap): stability over time, point-in-time."""
    v = cx.validator()
    rows = []
    for m in months:
        r = v.run(cx.cutoff(m), inference=False)
        for mid, M in r["mechanisms"].items():
            for k, t in M["tests"].items():
                f = t.get("primary") or {}
                rows.append({"decision_month": m, "test": k, "testable": t.get("testable"), "beta": f.get("beta"), "se": f.get("se"),
                             "p": f.get("p"), "p_holm": r["multiple_testing"]["p_adjusted"].get(k), "n": f.get("n"),
                             "sign_match": None if not f else (f["beta"] > 0) == (t["expected_sign"] > 0)})
    return pd.DataFrame(rows)


def _step(report: Dict, name: str, fn: Callable):
    t0 = time.time()
    try:
        out = fn()
        report["components"][name] = {"executed": True, "seconds": round(time.time() - t0, 1), "result": out}
        audit.log("pipeline", "demo", name, duration_s=round(time.time() - t0, 3))
        return out
    except Exception as e:  # recorded, never hidden
        report["components"][name] = {"executed": False, "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}
        audit.error("demo", name, e, duration_s=round(time.time() - t0, 3))
        audit.log("pipeline", "demo", name, "error", duration_s=round(time.time() - t0, 3), error=f"{type(e).__name__}: {e}")
        return None


def _demo_months(n: int = 3) -> List[str]:
    """Deterministic: the n development months with the largest |CPI surprise| in the frozen packets."""
    from causal_rag.agents.causal_rag_agents import packets
    w = protocol()["windows"]["development"]
    rows = [(abs(t["surprise_z"]), m) for m, p in packets().items() if w["start"] <= m <= w["end"]
            for t in p["triggers"] if t["trigger"] == "CPI" and "surprise_z" in t]
    return sorted(m for _, m in sorted(rows, reverse=True)[:n])


def run(provider: str = "engineering_mock", months: List[str] | None = None) -> dict:
    from causal_rag.agents import reliability
    from causal_rag.pipeline.historical import run_month
    from causal_rag.retrieval import documents
    report: Dict = {"title": "BNY Causal RAG - Phase 1 development demonstration", "generated_utc": pd.Timestamp.utcnow().isoformat(),
                    "protected_window": "sealed, never opened", "agent_provider": provider, "components": {}}
    _step(report, "upstream_pins", pf_adapter.verify_checkout)
    _step(report, "pinned_inputs_hash_check", lambda: _rehash_pinned())
    _step(report, "bloomberg_events", lambda: {**json.loads((bloomberg.DERIVED / "bloomberg_events_summary.json").read_text()),
                                               "alfred_release_date_check": bloomberg.check_release_dates()})
    mechs = cx.mechanisms()["mechanisms"]
    _step(report, "kg_mechanism_confirmation", lambda: {f"{mid}@{y}": causetrace.confirm_mechanism(m, y) for mid, m in mechs.items() for y in (2018, 2021)})
    _step(report, "document_ingestion", documents.ingestion_status)
    _step(report, "document_retrieval_examples", lambda: {
        f"{trig}@{m}": _doc_example(documents.retrieve(trig, text, cx.cutoff(m)))
        for trig, text, m in (("FOMC", "monetary policy tightening raises treasury yields", "2022-06"),
                              ("INDUSTRIAL_PRODUCTION", "industrial production output growth manufacturing", "2020-04"),
                              ("CPI", "inflation surprise raises treasury yields", "2021-05"))})
    for label, month in (("empirical_validation_training_end", protocol()["windows"]["training"]["end"]),
                         ("empirical_validation_development_end", protocol()["windows"]["development"]["end"])):
        res = _step(report, label, lambda m=month: cx.validator().run(cx.cutoff(m)))
        if res:
            (OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
            (OUTPUTS / "validation" / f"validation_{month}.json").write_text(json.dumps(res, indent=1, default=str))
    wf = _step(report, "walkforward_development", lambda: _wf_summary())
    from causal_rag.validation.sensitivity import audit_mechanism
    sens = _step(report, "sensitivity_M1_development_end", lambda: audit_mechanism(cx.event_data(), mechs["M1"], cx.cutoff(protocol()["windows"]["development"]["end"])))
    if sens:
        (OUTPUTS / "validation" / "sensitivity_M1_2022-12.json").write_text(json.dumps(sens, indent=1, default=str))
    months = months or _demo_months()
    report["demo_months"] = months
    for m in months:
        _step(report, f"pipeline_{m}", lambda m=m: _pipeline_summary(run_month(m, provider=provider)))
    _step(report, "reliability", reliability.report)
    (OUTPUTS / "demo").mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "demo" / "demo_report.json").write_text(json.dumps(report, indent=1, default=str))
    return report


def _rehash_pinned() -> dict:
    d = pf_adapter.checkout_dir()
    out = {}
    for m in pf_adapter.pins()["protofin"]["pinned_input_manifests"]:
        r = subprocess.run([sys.executable, "stage2/scoring/fetch_pinned_inputs.py", "--manifest", m["manifest"], "--out", m["out"]],
                           cwd=d, capture_output=True, text=True)
        lines = [line for line in r.stdout.splitlines() if line.strip()]
        out[m["manifest"]] = {"ok": sum(line.startswith("OK") for line in lines), "mismatch": sum(line.startswith("MISMATCH") for line in lines),
                              "exit": r.returncode}
    return out


def _wf_summary() -> dict:
    df = walkforward_table([m for m in sorted(cx.calendar()) if protocol()["windows"]["training"]["end"] <= m <= protocol()["windows"]["development"]["end"]])
    (OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUTS / "validation" / "walkforward_development.csv", index=False)
    s = {}
    for k, g in df[df["testable"] == True].groupby("test"):  # noqa: E712
        s[k] = {"cutoffs": int(len(g)), "sign_match_share": float(g["sign_match"].mean()), "holm_p_lt_0.05_share": float((g["p_holm"] < 0.05).mean()),
                "beta_first": float(g["beta"].iloc[0]), "beta_last": float(g["beta"].iloc[-1]), "n_last": int(g["n"].iloc[-1])}
    return s


def _doc_example(r: dict) -> dict:
    keep = ("chunk_id", "family", "source_url", "available_at_et")
    return {**{k: r[k] for k in ("cutoff", "coverage", "evidence_status", "eligible_chunks", "families_missing")},
            "supporting": [{k: c[k] for k in keep} for c in r["supporting"]], "contradicting": [{k: c[k] for k in keep} for c in r["contradicting"]],
            "all_before_cutoff": all(pd.Timestamp(c["available_at_et"]) < pd.Timestamp(r["cutoff"]) for c in r["supporting"] + r["contradicting"])}


def _pipeline_summary(r: dict) -> dict:
    hs = []
    for h in r["hypotheses"]:
        hs.append({"id": h["hypothesis"]["hypothesis_id"], "trigger": h["hypothesis"]["trigger"], "predicted_assets": h["hypothesis"]["predicted_assets"],
                   "predicted_mediators": h["hypothesis"]["predicted_mediators"], "kg_paths_cited": len(h["kg"]["cited_paths"]),
                   "testing_agent": h["testing_agent"]["label"] + f" ({h['testing_agent']['status']})",
                   "documents": h["documents"]["coverage"], "empirical": [(e["mechanism_id"], e["path_classification"], {k: v["classification"] for k, v in e["edges"].items()}) for e in h["empirical_validation"]],
                   "assessment": h["assessment"]})
    return {"decision_cutoff": r["decision_cutoff"], "window": r["window"], "variant": r["variant"], "evidence_configuration": r["evidence_configuration"],
            "is_mock": r["provenance"]["is_mock"], "hypotheses": hs}
