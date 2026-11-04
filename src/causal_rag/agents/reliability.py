"""Agent reliability against ProtoFin's pre-registered gates (unchanged thresholds).

Three separate things, never mixed:
1. `real_model_evaluation()`: the latest genuine model run (qwen3:4b, protocol 1.1, committed in ProtoFin at the
   pinned commit). G3b is re-scored here from the per-fixture rows with ProtoFin's own scorer; G3a is the
   recorded value (its inputs are not all in the slim month records). Added Phase 1 checks (hypothesis sign
   consistency, citation validity, tool behaviour, abstention) are computed from the 95 month records.
2. `pipeline_check()`: G3b through the engineering mock. A software wiring check, not a reliability result.
3. ProtoFin's oracle regression (tests/test_integration_protofin.py) shows the pipeline returns every expected
   status when the model answers correctly, separating software defects from model reasoning failures.
"""
from __future__ import annotations

import collections
import contextlib
import hashlib
import importlib
import json
from pathlib import Path
from typing import Dict, List

from causal_rag.adapters.protofin import checkout_dir, protofin
from causal_rag.config import OUTPUTS

BUNDLE = "native_backtest/out/ap3/qwen3_runs"
GATES = "native_backtest/config/ap3_reliability_gates_v1.json"
DURATION_SIGN = {("UST10Y", "IEF"): -1, ("IG_SPREAD", "LQD"): -1}


def _g3b_module():
    protofin()
    return importlib.import_module("native_backtest.scripts.ap3_g3b_fixtures")


def gates() -> dict:
    p = checkout_dir() / GATES
    return {"path": GATES, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "gates": json.loads(p.read_text()),
            "note": "read from the pinned ProtoFin commit; never edited or relaxed here"}


def hypothesis_quality(months: Dict[str, dict]) -> dict:
    n = unsupported = invalid = inconsistent = checkable = no_mediator = 0
    tool_calls = repeats = 0
    statuses = collections.Counter()
    examples: List[dict] = []
    for m, rec in sorted(months.items()):
        ha = rec.get("hypothesis_agent", {})
        calls = ha.get("tool_calls", [])
        tool_calls += len(calls)
        repeats += sum("repeat_of" in c or "duplicate_of" in c for c in calls)
        for h in rec.get("hypotheses", []):
            n += 1
            unsupported += bool(h.get("literature_unsupported"))
            invalid += len(h.get("invalid_path_ids_dropped", []))
            statuses[h.get("status") or (h.get("test") or {}).get("status") or "unknown"] += 1
            meds = {x["series"]: x["sign"] for x in h.get("predicted_mediators", [])}
            no_mediator += not meds
            for (med, asset), s in DURATION_SIGN.items():
                a = h.get("predicted_assets", {}).get(asset, 0)
                if med in meds and a != 0:
                    checkable += 1
                    if meds[med] * s != a:
                        inconsistent += 1
                        if len(examples) < 5:
                            examples.append({"hypothesis": h["id"], "mediator": {med: meds[med]}, "asset": {asset: a}})
    return {"months": len(months), "hypotheses": n, "literature_unsupported_share": unsupported / n if n else None,
            "invalid_path_ids_dropped": invalid, "no_mediator_share": no_mediator / n if n else None,
            "sign_consistency": {"checkable": checkable, "inconsistent": inconsistent,
                                 "inconsistent_share": inconsistent / checkable if checkable else None,
                                 "rule": "a hypothesis predicting a yield (spread) move must predict the opposite IEF (LQD) move", "examples": examples},
            "tool_calls_per_month": tool_calls / len(months) if months else None, "repeated_tool_call_share": repeats / tool_calls if tool_calls else None,
            "status_counts": dict(statuses),
            "abstention_share": statuses.get("Insufficient", 0) / n if n else None}


def real_model_evaluation() -> dict:
    d = checkout_dir() / BUNDLE
    summary = json.loads((d / "summary.json").read_text())
    rows = json.loads((d / "diagnostics/g3b_fixtures.json").read_text())
    g3b = _g3b_module().score(rows)
    recorded = summary["gates"]["G3b"]
    months = {p.stem: json.loads(p.read_text()) for p in sorted((d / "months").glob("*.json"))}
    g3a = summary["gates"]["G3a"]
    return {
        "source": {"bundle": BUNDLE, "model": summary["model_substitution"]["used"], "protocol": summary["protocol"],
                   "records_chain_sha256": summary["records_chain_sha256"], "cost_usd": summary.get("cost_usd")},
        "G3b_rescored": {**g3b, "matches_recorded": g3b["checks"] == recorded["checks"]},
        "G3a_recorded": {"checks": g3a["checks"], "pass": g3a["pass"]},
        "phase1_checks": hypothesis_quality(months),
        "verdict": "FAIL" if not (g3b["pass"] and g3a["pass"]) else "PASS",
        "classification_of_failures": {
            "software_defects": "fixed in protocol 1.1 (ProtoFin AP3_QWEN3_RUN1_DIAGNOSIS_2026-10-29.md); the oracle regression passes 30/30",
            "model_reasoning": "G3b accuracy and opposite-direction errors; directional fixtures mostly labelled Insufficient or wrong",
            "assessor_schema": "G3a schema-valid call rate 0.977 < 0.98, attributed to the vendored causal-rag-mvp assessor calls",
            "hypothesis_sign_inconsistency": "Phase 1 check: see phase1_checks.sign_consistency"},
    }


@contextlib.contextmanager
def _redirect(mod, path: Path):
    orig = mod.out_dir
    mod.out_dir = lambda provider: path
    try:
        yield
    finally:
        mod.out_dir = orig


def pipeline_check(provider: str = "engineering_mock") -> dict:
    mod = _g3b_module()
    out = OUTPUTS / "runs" / "reliability" / f"g3b_{provider}"
    with _redirect(mod, out):
        res = mod.run(provider)
    sc = mod.score(res["rows"])
    return {"provider": provider, "is_mock": provider == "engineering_mock", "calls": res["calls"], **sc,
            "meaning": "software wiring check through ProtoFin's unchanged G3b pipeline; NOT a reliability result" if provider == "engineering_mock"
            else "real-model reliability gate"}


def report() -> dict:
    r = {"gates": gates(), "real_model": real_model_evaluation(), "engineering_mock_pipeline_check": pipeline_check("engineering_mock")}
    d = OUTPUTS / "reliability"
    d.mkdir(parents=True, exist_ok=True)
    (d / "reliability_report.json").write_text(json.dumps(r, indent=1, default=str))
    return r
