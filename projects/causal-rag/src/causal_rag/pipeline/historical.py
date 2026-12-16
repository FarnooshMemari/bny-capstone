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

from causal_rag import audit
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
    from causal_rag.agents.reliability import sign_consistency
    sc = sign_consistency(h)
    if h["trigger"] in CPI_TRIGGERS and a.get("IEF", 0) != 0:
        notes = []
        e1 = meds.get("UST10Y", -a["IEF"])
        if sc.get("UST10Y_IEF") == "inconsistent":
            notes.append("hypothesis signs are internally inconsistent: UST10Y sign x (-1 duration) != IEF sign")
        if h["trigger"] == "CORE_CPI":
            notes.append("tested with the registered headline-CPI treatment; core CPI is a registered robustness treatment")
        out.append(("M1", {"M1.E1": e1, "M1.E2": -1, "M1.T": a["IEF"]}, notes))
    if h["trigger"] in GROWTH_TRIGGERS and a.get("SPY", 0) != 0:
        out.append(("M3", {"M3.E1": a["SPY"]}, ["pooled growth-surprise treatment; single-indicator variants are robustness checks"]))
    if "IG_SPREAD" in meds and a.get("LQD", 0) != 0:
        out.append(("M2", {"M2.E1": meds["IG_SPREAD"], "M2.E2": -1},
                    ["hypothesis signs are internally inconsistent: UST10Y and IG_SPREAD move together but LQD is given their sign"]
                    if sc.get("IG_SPREAD_LQD") == "inconsistent" else []))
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
            "provider": record["provider"], "model": record["model"], "is_mock": record["is_mock"], "variant": record.get("variant"),
            "agent_protocol": record.get("agent_protocol")}


def run_month(month: str, variant: Optional[str] = None, provider: Optional[str] = None, protocol: Optional[str] = None) -> dict:
    if f"{month}-01" >= str(sealed_from().date()):
        raise SealedWindowError(f"{month} is in the protected test window")
    with audit.stage("agents", "run_month", stream="agents", decision_month=month, provider=provider, variant=variant):
        rec = agents.run_months([month], variant, provider, protocol=protocol)[month]
    cutoff = cx.cutoff(month)
    log_agent_record(rec, month)
    if rec["packet"]["decision_time"] != cutoff.isoformat():
        raise ValueError(f"packet decision time {rec['packet']['decision_time']} != calendar cutoff {cutoff.isoformat()}")
    out = []
    tests = {t["hypothesis_id"]: t for t in rec["tests"]}
    for h in rec["hypothesis_agent"]["hypotheses"]:
        t = tests.get(h["hypothesis_id"], {})
        agent_status = None if rec["is_mock"] or t.get("failure") else t.get("status")
        hid = h["hypothesis_id"]
        audit.log("pipeline", "kg", "hypothesis_paths", decision_month=month, hypothesis_id=hid, graph_vintage=h["graph_vintage"],
                  path_ids=list(h.get("paths", {})), paths=h.get("paths", {}), invalid_path_ids=h.get("invalid_path_ids", []),
                  literature_unsupported=h.get("literature_unsupported"), confidence_caps=h.get("confidence_caps"),
                  citations=[{k: r.get(k) for k in ("paper_id", "year", "evidence_class")} for r in h.get("research_records", [])])
        with audit.stage("validation", "hypothesis_tests", stream="validation", decision_month=month, hypothesis_id=hid):
            emp = [_empirical(mid, s, notes, cutoff) for mid, s, notes in mechanism_signs(h)]
        for e in emp:
            audit.log("validation", "hypothesis_mechanism", "result", decision_month=month, hypothesis_id=hid, mechanism_id=e["mechanism_id"],
                      path_classification=e["path_classification"], path_reasons=e["path_reasons"], notes=e["notes"],
                      edges={k: {kk: v[kk] for kk in ("hypothesised_sign", "classification", "beta", "se_hac", "p", "p_holm", "n", "reasons")} for k, v in e["edges"].items()})
        with audit.stage("documents", "retrieve", decision_month=month, hypothesis_id=hid, trigger=h["trigger"]):
            docs = documents.retrieve(h["trigger"], h["mechanism"], cutoff)
        audit.log("pipeline", "documents", "evidence", decision_month=month, hypothesis_id=hid, coverage=docs["coverage"],
                  evidence_status=docs["evidence_status"], families_missing=docs["families_missing"], eligible_chunks=docs["eligible_chunks"],
                  supporting=[{k: c.get(k) for k in ("chunk_id", "family", "source_url", "available_at_et")} for c in docs["supporting"]],
                  contradicting=[{k: c.get(k) for k in ("chunk_id", "family", "source_url", "available_at_et")} for c in docs["contradicting"]])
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
    for hrec in out:
        a = hrec["assessment"]
        hid = hrec["hypothesis"]["hypothesis_id"]
        audit.log("pipeline", "decision", "final", "abstain" if a["abstain"] else "reported", decision_month=month, hypothesis_id=hid,
                  empirical_classification=a["empirical_classification"], agent_status=a["agent_status"], confidence=a["confidence"],
                  abstain=a["abstain"], reasons=a["reasons"], is_mock=rec["is_mock"])
        r = audit.current()
        if r is not None:
            r.decisions["abstain" if a["abstain"] else "reported"] += 1
            r.artifact(hid, {"decision_month": month, "decision_cutoff": str(cutoff), **hrec, "provenance": provenance(rec, cutoff)})
    result = {"decision_month": month, "decision_cutoff": str(cutoff), "phase": "1 (no allocation)", "window": _window(month),
              "variant": rec.get("variant"), "evidence_configuration": documents.ingestion_status()["configuration"],
              "hypothesis_agent_failure": rec["hypothesis_agent"].get("failure"), "hypotheses": out,
              "provenance": provenance(rec, cutoff), "limitations": LIMITATIONS}
    d = OUTPUTS / "runs" / "pipeline"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{month}__{rec.get('variant')}__{rec['provider']}.json").write_text(json.dumps(result, indent=1, default=str))
    return result


def _usage(meta: Optional[dict]) -> dict:
    return (meta or {}).get("usage") or {}


def log_agent_record(rec: dict, month: str) -> None:
    """Agent trace from the month record: turns, tool calls, model ids, tokens, citations, Testing Agent decisions."""
    r = audit.current()
    if r is None:
        return
    ha = rec["hypothesis_agent"]
    base = {"decision_month": month, "provider": rec["provider"], "model": rec["model"], "is_mock": rec["is_mock"], "variant": rec.get("variant"),
            "protocol": rec.get("protocol_fingerprint"), "packet_sha256": rec.get("packet_sha256"), "graph_vintage": rec["graph_vintage"]}
    audit.log("agents", "hypothesis_agent", "input", **base, triggers=[{k: t.get(k) for k in ("trigger", "direction", "surprise_z")} for t in rec["packet"]["triggers"]],
              library_sha256=rec["library_sha256"])
    for t in ha.get("turns", []):
        out = t.get("output") or {}
        meta = t.get("meta") or {}
        r.add_usage(_usage(meta), meta.get("usd"))
        audit.log("agents", "hypothesis_agent", "turn", **base, turn=t["turn"], action=out.get("action"), tool=out.get("tool"), args=out.get("args"),
                  final_answer_requested=t.get("final_answer_requested"), cached=meta.get("cached"), usage=_usage(meta), done_reason=meta.get("done_reason"),
                  n_hypotheses=len(out.get("hypotheses", [])) if out.get("action") == "final" else None)
    for i, c in enumerate(ha.get("tool_calls", [])):
        audit.log("agents", "kg", "tool_call", **base, call=i, tool=c.get("tool"), args=c.get("args"), duplicate_of=c.get("duplicate_of", c.get("repeat_of")),
                  error=(c.get("result") or {}).get("error") if isinstance(c.get("result"), dict) else None)
    if ha.get("failure"):
        audit.log("agents", "hypothesis_agent", "failure", "error", **base, failure=ha["failure"])
        audit.log("errors", "hypothesis_agent", "failure", "error", **base, failure=ha["failure"])
    for h in ha.get("hypotheses", []):
        audit.log("agents", "hypothesis_agent", "hypothesis", **base, hypothesis_id=h["hypothesis_id"], trigger=h["trigger"], channel=h["channel"],
                  mechanism=h["mechanism"], predicted_mediators=h["predicted_mediators"], predicted_assets=h["predicted_assets"],
                  confidence=h["confidence"], confidence_applied=h["confidence_applied"], path_ids=h["path_ids"], invalid_path_ids=h.get("invalid_path_ids"))
    for t in rec.get("tests", []):
        rejected, n_quotes = [], 0
        for run in t.get("runs", []):
            for m in (run.get("plan_meta"), run.get("assess_meta")):
                r.add_usage(_usage(m), (m or {}).get("usd"))
            for it in run.get("assessments", []):
                for side in ("supporting_evidence", "contradicting_evidence"):
                    for q in it.get(side) or []:
                        n_quotes += 1
                        if q.get("citation_status") != "valid":
                            rejected.append({"seed": run["seed"], "edge_id": it.get("edge_id"), "side": side, "chunk_id": q.get("chunk_id"), "citation_status": q.get("citation_status")})
                if it.get("label") and it.get("label") != it.get("validated_label"):
                    rejected.append({"seed": run["seed"], "edge_id": it.get("edge_id"), "downgraded": f"{it.get('label')} -> {it.get('validated_label')}"})
        audit.log("agents", "testing_agent", "decision", "error" if t.get("failure") else "ok", **base, hypothesis_id=t["hypothesis_id"], testing_status=t.get("status"),
                  run_statuses=t.get("run_statuses"), run_agreement=t.get("run_agreement"), conflict=t.get("conflict"), confidence=t.get("confidence"),
                  confidence_caps=t.get("confidence_caps"), rivals=[{"seed": x["seed"], "rival_path_id": x["plan"]["rival"]["rival_path_id"], "valid": x.get("rival_valid")} for x in t.get("runs", [])],
                  quotes=n_quotes, rejected_citations=rejected, mediator_tests=[{k: m.get(k) for k in ("series", "result", "z")} for run in t.get("runs", [])[:1] for m in run.get("mediator_tests", [])],
                  evidence_pool=t.get("evidence_pool"), failure=t.get("failure"))
        if t.get("failure"):
            audit.log("errors", "testing_agent", "failure", "error", **base, hypothesis_id=t["hypothesis_id"], failure=t["failure"])


def _window(month: str) -> str:
    w = protocol()["windows"]
    for k in ("training", "development"):
        if w[k]["start"] <= month <= w[k]["end"]:
            return k
    raise SealedWindowError(month)
