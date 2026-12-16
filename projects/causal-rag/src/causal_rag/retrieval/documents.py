"""Historical document retrieval over ProtoFin's official-document corpus (Fed, Census, BLS).

Ingestion is ProtoFin's (resumable fetcher, document-printed release times, canaries, audit); this module
adds strict cutoff filtering, supporting/contradicting retrieval with traceable citations, and explicit
coverage: when the document family that would speak to a trigger is missing (BLS is blocked), the result
says so and is never counted as evidence against the hypothesis.
"""
from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from typing import Dict, List

import pandas as pd

from causal_rag import audit
from causal_rag.adapters.protofin import checkout_dir, protofin
from causal_rag.config import assert_not_sealed
from causal_rag.data.pit import LeakageError, to_cutoff

FAMILIES = ("fomc_statement", "fomc_minutes", "fed_g17_industrial_production", "census_advance_retail_sales",
            "bls_employment_situation", "bls_cpi", "bls_ppi")
TRIGGER_FAMILIES = {"CPI": ["bls_cpi"], "CORE_CPI": ["bls_cpi"], "PPI": ["bls_ppi"], "NFP": ["bls_employment_situation"],
                    "AHE": ["bls_employment_situation"], "RETAIL_SALES": ["census_advance_retail_sales"],
                    "INDUSTRIAL_PRODUCTION": ["fed_g17_industrial_production"], "ISM_MANUFACTURING": [],
                    "FOMC": ["fomc_statement", "fomc_minutes"], "MARKET_STRESS": ["fomc_statement", "fomc_minutes"],
                    "GROWTH": ["bls_employment_situation", "census_advance_retail_sales", "fed_g17_industrial_production"],
                    "CREDIT_CONDITIONS": ["fomc_minutes"]}
CONTRA_TERMS = "however although despite offset weaker than expected decline unchanged little effect uncertainty risk"


def _paths():
    d = checkout_dir() / "native_backtest"
    return {"fetch_log": d / "data/_corpus_raw/fetch_log.jsonl", "chunks": d / "data/_corpus/chunks.jsonl",
            "manifest": d / "out/ap3/corpus_manifest_v1.json", "checks": d / "out/ap3/corpus_checks_v1.json"}


def ingestion_status() -> dict:
    p = _paths()
    fetched: Counter = Counter()
    blocked: Dict[str, list] = {}
    if p["fetch_log"].exists():
        for line in p["fetch_log"].read_text().splitlines():
            r = json.loads(line)
            if r["status"] == 200 and r.get("file"):
                fetched[r["family"]] += 1
            elif r["status"] != 200:
                blocked.setdefault(r["family"], []).append({"url": r["url"], "status": r["status"], "retrieved_utc": r["retrieved_utc"]})
    built = Counter()
    if p["chunks"].exists():
        built = Counter(c["family"] for c in load_chunks() if c["family"] != "canary")
    fams = {}
    for f in FAMILIES:
        if built.get(f):
            st = "built"
        elif fetched.get(f):
            st = "fetched_not_built"
        elif f in blocked:
            st = "blocked"
        else:
            st = "not_fetched"
        fams[f] = {"status": st, "documents_fetched": fetched.get(f, 0), "chunks": built.get(f, 0), "blocked_responses": blocked.get(f, [])[:3]}
    missing = [f for f, v in fams.items() if v["status"] != "built"]
    return {"families": fams, "missing_families": missing, "complete": not missing,
            "configuration": "historical_documents" if not missing else ("reduced_evidence" if len(missing) == len(FAMILIES) else "partial_documents"),
            "note": "BLS returned HTTP 403 to the descriptive research User-Agent; BLS policy asks robots for owner contact details. "
                    "Missing families are reported, never treated as negative evidence."}


@lru_cache(maxsize=1)
def load_chunks() -> List[dict]:
    p = _paths()["chunks"]
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines()]


@lru_cache(maxsize=1)
def _manifest() -> Dict[str, dict]:
    p = _paths()["manifest"]
    if not p.exists():
        return {}
    m = json.loads(p.read_text())
    docs = m.get("documents", m if isinstance(m, list) else [])
    return {d["doc_id"]: d for d in docs} if isinstance(docs, list) else docs


def eligible_chunks(cutoff) -> List[dict]:
    c = to_cutoff(cutoff)
    assert_not_sealed(c, "document retrieval")
    out = [ch for ch in protofin().corpus.eligible(load_chunks(), c) if ch.get("role") != "canary"]
    late = [ch["chunk_id"] for ch in out if pd.Timestamp(ch["available_at_et"]) >= c]
    if late:
        raise LeakageError(f"{len(late)} chunk(s) not public before {c}: {late[:3]}")
    allc = load_chunks()
    audit.log("pipeline", "documents", "pit_filter", cutoff=str(c), chunks_total=len(allc), eligible=len(out),
              excluded_not_yet_public=sum(1 for ch in allc if ch.get("role") != "canary") - len(out),
              canaries_excluded=sum(1 for ch in allc if ch.get("role") == "canary"),
              latest_eligible_available_at=max((ch["available_at_et"] for ch in out), default=None))
    return out


def citation(ch: dict) -> dict:
    d = _manifest().get(ch["doc_id"], {})
    return {"chunk_id": ch["chunk_id"], "doc_id": ch["doc_id"], "family": ch["family"], "source_url": d.get("url") or d.get("source_url"),
            "raw_sha256": d.get("raw_sha256"), "available_at_et": ch["available_at_et"],
            "available_at_source": d.get("available_at_source"), "excerpt": ch["text"][:400]}


def _bm25():
    """causal-rag-mvp BM25 (vendored in ProtoFin @ 389f826), exactly as the Testing Agent uses it."""
    return protofin().testing_agent.BM25


def retrieve(trigger: str, mechanism_text: str, cutoff, k: int = 4, rival_text: str = "") -> dict:
    """Balanced BM25 retrieval (causal-rag-mvp BM25, unchanged) of supporting and contradicting excerpts."""
    status = ingestion_status()
    wanted = TRIGGER_FAMILIES.get(trigger, [])
    missing = [f for f in wanted if f in status["missing_families"]]
    pool = eligible_chunks(cutoff)
    base = {"cutoff": str(to_cutoff(cutoff)), "trigger": trigger, "families_relevant": wanted, "families_missing": missing,
            "eligible_chunks": len(pool), "configuration": status["configuration"]}
    if missing and len(missing) == len(wanted):
        return {**base, "supporting": [], "contradicting": [], "coverage": "missing_family",
                "evidence_status": "not evaluated: the document family for this trigger is unavailable (not negative evidence)"}
    if not pool:
        return {**base, "supporting": [], "contradicting": [], "coverage": "no_eligible_documents",
                "evidence_status": "not evaluated: no document was public before the cutoff"}
    index = _bm25()(pool)
    sup = index.top(mechanism_text, k)
    seen = {c["chunk_id"] for c in sup}
    con = index.top(f"{mechanism_text} {rival_text} {CONTRA_TERMS}", k, exclude=seen)
    return {**base, "supporting": [citation(c) for c in sup], "contradicting": [citation(c) for c in con],
            "coverage": "partial" if missing else "complete",
            "evidence_status": "retrieved candidates only: relevance and direction are judged by the Testing Agent's validated assessor"}


BLS_FAMILIES = ("bls_employment_situation", "bls_cpi", "bls_ppi")


def fetch_bls(contact: str) -> int:
    """Re-try the official BLS archives with a User-Agent that names a contact, as BLS's robot policy requires.

    Uses ProtoFin's fetcher unchanged (same URLs, 2 s spacing, one attempt, every response logged with SHA-256);
    the only change is the contact appended to the configured User-Agent. No other header is altered and nothing
    is retried beyond ProtoFin's own rule. The contact is never written to the audit log.
    """
    import importlib
    import sys

    if "@" not in contact and not contact.startswith("http"):
        raise ValueError("contact must be an e-mail address or URL that BLS can use to reach the operator")
    pf = protofin()
    fetch = importlib.import_module("native_backtest.scripts.ap3_corpus_fetch")
    original = pf.corpus.load_sources

    def with_contact():
        src = dict(original())
        src["user_agent"] = f"{src['user_agent']}; contact: {contact}"
        return src

    fetch.corpus.load_sources = with_contact
    audit.log("pipeline", "documents", "bls_fetch_attempt", families=list(BLS_FAMILIES), contact_supplied=True,
              note="ProtoFin fetcher; User-Agent = configured UA + operator contact (contact redacted)")
    try:
        argv, sys.argv = sys.argv, ["ap3_corpus_fetch", "--families", ",".join(BLS_FAMILIES)]
        return fetch.main()
    finally:
        sys.argv = argv
        fetch.corpus.load_sources = original
