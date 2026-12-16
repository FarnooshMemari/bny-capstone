"""Document cutoffs, missing-family handling, hypothesis-to-mechanism mapping and the abstention table."""
import pandas as pd
import pytest

from causal_rag.config import NY
from causal_rag.data.pit import LeakageError
from causal_rag.pipeline import historical as hist
from causal_rag.retrieval import documents as docs


class _Corpus:
    @staticmethod
    def eligible(chunks, t):            # ProtoFin rule: strictly before the decision time
        return [c for c in chunks if pd.Timestamp(c["available_at_et"]) < pd.Timestamp(t)]


def _chunks():
    mk = lambda i, fam, t, role="document": {"chunk_id": f"d{i}#c0", "doc_id": f"d{i}", "family": fam, "role": role,
                                              "available_at_et": t, "text": f"inflation interest rates monetary policy doc {i}"}
    return [mk(1, "fomc_statement", "2019-05-01T14:00:00-04:00"), mk(2, "fomc_minutes", "2019-05-31T20:00:00-04:00"),
            mk(3, "fomc_minutes", "2019-06-19T14:00:00-04:00"), mk(9, "canary", "2028-01-01T08:30:00-05:00", "canary")]


@pytest.fixture
def fake_corpus(monkeypatch):
    monkeypatch.setattr(docs, "load_chunks", _chunks)
    monkeypatch.setattr(docs, "protofin", lambda: type("P", (), {"corpus": _Corpus})())
    monkeypatch.setattr(docs, "_manifest", lambda: {})
    monkeypatch.setattr(docs, "_bm25", lambda: _TinyBM25)


class _TinyBM25:
    """Stand-in ranking for unit tests (the real BM25 is exercised in the integration tests)."""
    def __init__(self, docs):
        self.docs = docs

    def top(self, query, k, exclude=()):
        q = set(query.lower().split())
        ranked = sorted(self.docs, key=lambda d: -len(q & set(d["text"].lower().split())))
        return [d for d in ranked if d["chunk_id"] not in exclude][:k]


def test_document_cutoff_is_strict(fake_corpus):
    cut = pd.Timestamp("2019-05-31 20:00", tz=NY)
    ids = {c["doc_id"] for c in docs.eligible_chunks(cut)}
    assert ids == {"d1"}                     # d2 published exactly at the cutoff is not eligible; d3 later; canary never


def test_document_retrieval_refuses_sealed_window(fake_corpus):
    from causal_rag.config import SealedWindowError
    with pytest.raises(SealedWindowError):
        docs.eligible_chunks(pd.Timestamp("2023-02-28 20:00", tz=NY))


def test_missing_family_is_not_negative_evidence(fake_corpus, monkeypatch):
    monkeypatch.setattr(docs, "ingestion_status", lambda: {"missing_families": ["bls_cpi", "bls_ppi", "bls_employment_situation"],
                                                         "configuration": "partial_documents"})
    r = docs.retrieve("CPI", "inflation raises yields", pd.Timestamp("2019-05-31 20:00", tz=NY))
    assert r["coverage"] == "missing_family" and r["supporting"] == [] and r["contradicting"] == []
    assert "not negative evidence" in r["evidence_status"]
    r2 = docs.retrieve("FOMC", "monetary policy tightening raises yields", pd.Timestamp("2019-05-31 20:00", tz=NY))
    assert r2["coverage"] == "complete" and all(c["available_at_et"] < "2019-05-31T20:00" for c in r2["supporting"] + r2["contradicting"])


def _h(trigger, assets, meds=()):
    return {"trigger": trigger, "predicted_assets": {"SPY": 0, "IEF": 0, "LQD": 0, **assets},
            "predicted_mediators": [{"series": s, "sign": g} for s, g in meds]}


def test_mechanism_mapping_uses_hypothesis_signs():
    (m, s, notes), = hist.mechanism_signs(_h("CPI", {"IEF": -1}, [("UST10Y", 1)]))
    assert m == "M1" and s == {"M1.E1": 1, "M1.E2": -1, "M1.T": -1} and not notes
    (m, s, notes), = hist.mechanism_signs(_h("CPI", {"IEF": 1}, [("UST10Y", 1)]))
    assert "internally inconsistent" in notes[0]
    assert hist.mechanism_signs(_h("CPI", {"SPY": 1})) == []                 # no registered test: not tested
    assert hist.mechanism_signs(_h("NFP", {"SPY": -1}))[0][1] == {"M3.E1": -1}
    assert hist.mechanism_signs(_h("FOMC", {"LQD": -1}, [("IG_SPREAD", 1)]))[0][0] == "M2"


def _emp(cls, notes=()):
    return {"path_classification": cls, "notes": list(notes)}


def test_abstention_table():
    a = hist.assess([], None, "High")
    assert a["abstain"] and a["empirical_classification"] == "Not tested"
    assert hist.assess([_emp("Insufficient")], "Supported", "High")["abstain"]
    s = hist.assess([_emp("Supported")], None, "High")
    assert not s["abstain"] and s["confidence"] == "Medium"            # never High in Phase 1
    c = hist.assess([_emp("Supported")], "Contradicted", "Medium")
    assert c["abstain"] and c["confidence"] == "Low"                   # agent and data disagree
    assert hist.assess([_emp("Supported", ["hypothesis signs are internally inconsistent: x"])], None, "High")["abstain"]
    assert hist.assess([_emp("Contradicted")], None, "Low")["empirical_classification"] == "Contradicted"
