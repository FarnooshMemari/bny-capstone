"""Phase 1 historical pipeline: hypotheses -> KG paths -> documents -> evidence assessment -> empirical validation.

For a decision month m with cutoff T (20:00 ET, last trading day):
1. Hypothesis Agent proposes signed hypotheses from m's frozen event packet, grounded in graph vintage year(T)-1.
2. Testing Agent assesses each one (rivals, balanced retrieval, validated quotes, mediator tests, rubric).
3. Document retrieval returns supporting / contradicting official documents public before T.
4. The empirical validator tests the matching registered mechanism with the hypothesis's own signs, using
   only events complete by T.
5. The output records every result with provenance, limitations and an explicit abstention decision.
No allocation, forecast scoring or portfolio construction happens in Phase 1.
"""
from __future__ import annotations

import hashlib
import json
import logging
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from causal_rag.adapters.protofin import pins, protofin
from causal_rag.agents import causal_rag_agents as agents
from causal_rag.config import CONFIGS, DERIVED, OUTPUTS, SealedWindowError, protocol, sealed_from
from causal_rag.pipeline import context as cx
from causal_rag.retrieval import documents

log = logging.getLogger(__name__)
CPI_TRIGGERS, GROWTH_TRIGGERS = {"CPI", "CORE_CPI"}, {"NFP", "RETAIL_SALES", "INDUSTRIAL_PRODUCTION", "ISM_MANUFACTURING"}
LIMITATIONS = [
    "Empirical classifications describe historical associations under registered criteria; they are not causal identification.",
    "Same-day mediator and outcome are both measured at the close, so mediation is a decomposition consistent with the path, not proof of it.",
    "IG_SPREAD is a proxy (Moody's Baa minus 10y Treasury), not an investment-grade OAS.",
    "No pinned point-in-time credit-conditions series exists, so the credit-conditions edge is untested (Insufficient).",
    "BLS documents (CPI, PPI, Employment Situation) are unavailable (HTTP 403); their absence is not negative evidence.",
    "FF_FUTURES_6M is unavailable; the workbook's monthly policy_6m series is not equivalent (see docs/LIMITATIONS.md).",
    "Release times are the agencies' standard schedules; the Bloomberg workbook records dates only.",
]


def mechanism_signs(h: dict) -> List[Tuple[str, Dict[str, int], List[str]]]:
    """Registered mechanisms that test this hypothesis, with the hypothesis's own signs."""
    a = h["predicted_assets"]
    meds = {m["series"]: m["sign"] for m in h.get("predicted_mediators", [])}
    out = []
    if h["trigger"] in CPI_TRIGGERS and a.get("IEF", 0) != 0:
        notes = []
        e1 = meds.get("UST10Y", -a["IEF"])
        if "UST10Y" in meds and meds["UST10Y"] != -a["IEF"]:
            notes.append("hypothesis signs are internally inconsistent: UST10Y sign x (-1 duration) != IEF sign")
        if h["trigger"] == "CORE_CPI":
            notes.append("tested with the registered headline-CPI treatment; core CPI is a registered robustness treatment")
        out.append(("M1", {"M1.E1": e1, "M1.E2": -1, "M1.T": a["IEF"]}, notes))
    if h["trigger"] in GROWTH_TRIGGERS and a.get("SPY", 0) != 0:
        out.append(("M3", {"M3.E1": a["SPY"]}, ["pooled growth-surprise treatment; single-indicator variants are robustness checks"]))
    if "IG_SPREAD" in meds and a.get("LQD", 0) != 0:
        out.append(("M2", {"M2.E1": meds["IG_SPREAD"], "M2.E2": -1}, []))
    return out


@lru_cache(maxsize=64)
def _validate(cutoff_iso: str, signs: Tuple[Tuple[str, int], ...]) -> dict:
    return cx.validator().run(cutoff_iso, dict(signs))


def _empirical(mid: str, signs: Dict[str, int], notes: List[str], cutoff) -> dict:
    v = _validate(str(cutoff), tuple(sorted(signs.items())))
    m = v["mechanisms"][mid]
    edges = {}
    for k, t in m["tests"].items():
        f = t.get("primary") or {}
        edges[k] = {"from": t["from"], "to": t["to"], "hypothesised_sign": t["expected_sign"], "classification": t.get("classification"),
                    "beta": f.get("beta"), "se_hac": f.get("se"), "p": f.get("p"), "p_holm": t.get("p_holm"), "ci95": f.get("ci95"),
                    "n": f.get("n"), "unit": t.get("unit"), "permutation_p": t.get("permutation_p"),
                    "placebos": t.get("placebos"), "robustness_sign_share": t.get("robustness_sign_share"),
                    "walkforward_sign_share": t.get("walkforward_sign_share"), "reasons": t.get("reasons") or ([t.get("reason")] if t.get("reason") else [])}
    diag = m.get("path_diagnostics", {})
    return {"mechanism_id": mid, "label": m["label"], "treatment_definition": m["treatment_definition"], "edges": edges,
            "path_classification": m["path_classification"], "path_reasons": m["path_reasons"],
            "mediation": diag.get("mediation"), "competing_explanations": {k: v for k, v in diag.items() if k.startswith("competing")},
            "temporal_order": diag.get("temporal_order"), "notes": notes, "multiple_testing": v["multiple_testing"]["method"],
            "interpretation": v["interpretation"]}


def assess(empirical: List[dict], agent_status: Optional[str], hyp_conf: str) -> dict:
    """Decision table (docs/METHODOLOGY.md#abstention). Never 'High' in Phase 1: causation is not identified."""
    if any("internally inconsistent" in n for e in empirical for n in e.get("notes", [])):
        return {"empirical_classification": "Not assessed", "agent_status": agent_status, "abstain": True, "confidence": None,
                "reasons": ["hypothesis signs are internally inconsistent (yield/spread vs bond price); not a falsifiable path as stated"]}
    tested = [e["path_classification"] for e in empirical]
    emp = "Not tested" if not tested else ("Contradicted" if "Contradicted" in tested else ("Supported" if "Supported" in tested else "Insufficient"))
    reasons = []
    if emp in ("Not tested", "Insufficient"):
        reasons.append("no registered empirical test" if emp == "Not tested" else "empirical evidence insufficient under the registered criteria")
        return {"empirical_classification": emp, "agent_status": agent_status, "abstain": True, "confidence": None, "reasons": reasons}
    conflict = agent_status in ("Supported", "Contradicted") and agent_status != emp
    if conflict:
        return {"empirical_classification": emp, "agent_status": agent_status, "abstain": True, "confidence": "Low",
                "reasons": [f"Testing Agent ({agent_status}) disagrees with the empirical classification ({emp})"]}
    conf = "Medium" if hyp_conf in ("Medium", "High") else "Low"
    if agent_status is None:
        reasons.append("Testing Agent result excluded (mock or unavailable): empirical evidence only")
    return {"empirical_classification": emp, "agent_status": agent_status, "abstain": False, "confidence": conf, "reasons": reasons}


def _file_sha(p) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def provenance(record: dict, cutoff) -> dict:
    pf = protofin()
    up = pins()
    return {"protofin_commit": up["protofin"]["commit"], "causetrace_commit": up["causetrace"]["commit"],
            "agent_protocol_fingerprint": pf.protocol.fingerprint(), "graph_vintage": record["graph_vintage"],
            "library_sha256": record["library_sha256"], "packet_sha256": record.get("packet_sha256"), "decision_cutoff": str(cutoff),
            "configs": {p.name: _file_sha(p) for p in sorted(CONFIGS.glob("*.json"))},
            "bloomberg_events_summary_sha256": _file_sha(DERIVED / "bloomberg_events_summary.json"),
            "provider": record["provider"], "model": record["model"], "is_mock": record["is_mock"], "variant": record.get("variant")}


def run_month(month: str, variant: Optional[str] = None, provider: Optional[str] = None) -> dict:
    if f"{month}-01" >= str(sealed_from().date()):
        raise SealedWindowError(f"{month} is in the protected test window")
    rec = agents.run_months([month], variant, provider)[month]
    cutoff = cx.cutoff(month)
    if rec["packet"]["decision_time"] != cutoff.isoformat():
        raise ValueError(f"packet decision time {rec['packet']['decision_time']} != calendar cutoff {cutoff.isoformat()}")
    out = []
    tests = {t["hypothesis_id"]: t for t in rec["tests"]}
    for h in rec["hypothesis_agent"]["hypotheses"]:
        t = tests.get(h["hypothesis_id"], {})
        agent_status = None if rec["is_mock"] or t.get("failure") else t.get("status")
        emp = [_empirical(mid, s, notes, cutoff) for mid, s, notes in mechanism_signs(h)]
        docs = documents.retrieve(h["trigger"], h["mechanism"], cutoff)
        out.append({
            "hypothesis": {k: h.get(k) for k in ("hypothesis_id", "trigger", "channel", "mechanism", "predicted_mediators", "predicted_assets",
                                                 "confidence", "confidence_applied", "confidence_caps", "literature_unsupported", "horizon")},
            "kg": {"graph_vintage": h["graph_vintage"], "cited_paths": h.get("paths", {}), "invalid_path_ids": h.get("invalid_path_ids", []),
                   "research_records": [{k: r.get(k) for k in ("title", "year", "evidence_class", "paper_id")} for r in h.get("research_records", [])]},
            "testing_agent": {"status": t.get("status"), "run_statuses": t.get("run_statuses"), "run_agreement": t.get("run_agreement"),
                              "conflict": t.get("conflict"), "failure": t.get("failure"), "evidence_pool": t.get("evidence_pool"),
                              "is_mock": rec["is_mock"], "label": "MOCK OUTPUT - not a finding" if rec["is_mock"] else "model output"},
            "documents": docs,
            "empirical_validation": emp,
            "assessment": assess(emp, agent_status, h["confidence_applied"]),
            "causal_validation": "not established",
        })
    result = {"decision_month": month, "decision_cutoff": str(cutoff), "phase": "1 (no allocation)", "window": _window(month),
              "variant": rec.get("variant"), "evidence_configuration": documents.ingestion_status()["configuration"],
              "hypothesis_agent_failure": rec["hypothesis_agent"].get("failure"), "hypotheses": out,
              "provenance": provenance(rec, cutoff), "limitations": LIMITATIONS}
    d = OUTPUTS / "runs" / "pipeline"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{month}__{rec.get('variant')}__{rec['provider']}.json").write_text(json.dumps(result, indent=1, default=str))
    return result


def _window(month: str) -> str:
    w = protocol()["windows"]
    for k in ("training", "development"):
        if w[k]["start"] <= month <= w[k]["end"]:
            return k
    raise SealedWindowError(month)
