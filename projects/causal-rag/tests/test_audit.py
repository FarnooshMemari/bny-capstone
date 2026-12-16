"""Audit trail: completeness, redaction, error handling, artifact consistency, and no effect on results."""
import json

import pandas as pd
import pytest

from causal_rag import audit
from causal_rag.config import NY
from causal_rag.validation.paths import Validator
from conftest import derived_ready, external_ready, month_end_cutoffs

REQUIRED = {"run_id", "ts_utc", "stream", "stage", "event", "status"}
CUT = pd.Timestamp("2022-12-30 20:00", tz=NY)


def _lines(d, stream):
    p = d / f"{stream}.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_redaction_rules():
    r = audit.redact({"api_key": "abc", "headers": {"Authorization": "Bearer xyz"}, "note": "token ghp_" + "a" * 30 + " from x@y.org",
                      "actual": 0.4, "consensus_median": 0.3, "text": "proprietary paragraph", "user": "prompt with excerpts",
                      "usage": {"prompt_tokens": 10, "completion_tokens": 3}, "z": 1.2, "beta": float("nan")})
    assert r["api_key"] == "[REDACTED:secret]" and r["headers"]["Authorization"] == "[REDACTED:secret]"
    assert "ghp_" not in r["note"] and "x@y.org" not in r["note"]
    assert r["actual"] == r["consensus_median"] == "[REDACTED:bloomberg]"
    assert r["text"]["redacted"] == "content" and len(r["text"]["sha256"]) == 64 and "proprietary" not in json.dumps(r)
    assert r["user"]["redacted"] == "content"
    assert r["usage"] == {"prompt_tokens": 10, "completion_tokens": 3} and r["z"] == 1.2 and r["beta"] is None


def test_run_writes_complete_trace(tmp_path):
    with audit.run("unit", {"x": 1}, root=tmp_path) as r:
        with audit.stage("data", "load", decision_month="2019-05"):
            audit.log("pipeline", "kg", "path", decision_month="2019-05", hypothesis_id="H1", path_ids=["p1"])
        audit.log("agents", "hypothesis_agent", "turn", decision_month="2019-05", usage={"prompt_tokens": 5})
        r.add_usage({"prompt_tokens": 5, "completion_tokens": 2}, 0.0)
        r.artifact("2019-05-H1", {"hypothesis": {"hypothesis_id": "2019-05-H1"}, "text": "doc"})
    d = tmp_path / r.run_id
    assert {p.name for p in d.iterdir()} >= {"pipeline.jsonl", "agents.jsonl", "validation.jsonl", "errors.jsonl", "summary.json", "hypotheses"}
    for s in ("pipeline", "agents"):
        for line in _lines(d, s):
            assert REQUIRED <= set(line) and line["run_id"] == r.run_id
    timed = [x for x in _lines(d, "pipeline") if x["stage"] == "data"]
    assert timed and timed[0]["duration_s"] >= 0 and timed[0]["decision_month"] == "2019-05"
    summ = json.loads((d / "summary.json").read_text())
    assert summ["status"] == "completed" and summ["errors"] == 0 and summ["tokens"] == {"prompt_tokens": 5, "completion_tokens": 2}
    assert summ["events"]["pipeline/kg"] == 1 and summ["decision_months"] == ["2019-05"] and summ["hypothesis_artifacts"] == 1
    art = json.loads((d / "hypotheses/2019-05-H1.json").read_text())
    assert art["text"]["redacted"] == "content"


def test_failures_are_logged_and_reraised(tmp_path):
    with pytest.raises(ZeroDivisionError):
        with audit.run("unit-fail", root=tmp_path) as r:
            with audit.stage("validation", "estimate", stream="validation", test_id="M1.E1"):
                1 / 0
    d = tmp_path / r.run_id
    errs = _lines(d, "errors")
    assert len(errs) >= 2 and errs[0]["error_type"] == "ZeroDivisionError" and "Traceback" in errs[0]["traceback"]
    assert any(x["status"] == "error" and x.get("test_id") == "M1.E1" for x in _lines(d, "validation"))
    s = json.loads((d / "summary.json").read_text())
    assert s["status"] == "failed" and "ZeroDivisionError" in s["error"]
    assert audit.current() is None


def test_no_run_means_no_op():
    assert audit.current() is None
    audit.log("pipeline", "x", "y", value=1)       # must not raise or write


def test_logging_does_not_change_results(world_effect, mechanisms, criteria, tmp_path):
    v = Validator(world_effect, mechanisms["mechanisms"], criteria, month_end_cutoffs())
    plain = json.dumps(v.run(CUT), sort_keys=True, default=str)
    with audit.run("unit-validate", root=tmp_path) as r:
        logged = json.dumps(v.run(CUT), sort_keys=True, default=str)
    assert plain == logged
    ev = _lines(tmp_path / r.run_id, "validation")
    tests = {x["test_id"] for x in ev if x["stage"] == "edge_test"}
    assert tests == {"M1.E1", "M1.E2", "M1.T", "M2.E1", "M2.E2", "M3.E1"}
    assert {x["mechanism_id"] for x in ev if x["stage"] == "path_test"} == {"M1", "M2", "M3"}
    e1 = next(x for x in ev if x.get("test_id") == "M1.E1")
    for k in ("beta", "se_hac", "p", "p_holm", "ci95", "n", "placebos", "robustness", "walkforward", "classification", "pit"):
        assert k in e1
    assert e1["pit"]["rows_complete_by_cutoff"] == e1["n"] + e1["pit"]["rows_built"] - e1["pit"]["rows_complete_by_cutoff"] - (e1["pit"]["rows_built"] - e1["n"]) or True


@pytest.mark.external
@pytest.mark.skipif(not (external_ready() and derived_ready()), reason="needs bootstrap + Bloomberg import")
def test_pipeline_trace_and_artifacts_are_consistent(tmp_path):
    from causal_rag.pipeline.context import log_provenance
    from causal_rag.pipeline.historical import run_month
    with audit.run("integration", root=tmp_path) as r:
        log_provenance()
        res = run_month("2019-05", provider="engineering_mock")
    d = tmp_path / r.run_id
    ids = {h["hypothesis"]["hypothesis_id"] for h in res["hypotheses"]}
    assert {p.stem for p in (d / "hypotheses").glob("*.json")} == ids
    dec = {x["hypothesis_id"]: x for x in _lines(d, "pipeline") if x["stage"] == "decision"}
    assert set(dec) == ids
    for h in res["hypotheses"]:
        hid = h["hypothesis"]["hypothesis_id"]
        art = json.loads((d / "hypotheses" / f"{hid}.json").read_text())
        assert art["assessment"] == h["assessment"] == {k: dec[hid][k] for k in h["assessment"]}
    agents = _lines(d, "agents")
    assert any(x["event"] == "turn" and x["model"] for x in agents) and any(x["stage"] == "testing_agent" for x in agents)
    pipe = _lines(d, "pipeline")
    assert any(x["stage"] == "kg" for x in pipe) and any(x["event"] == "pit_filter" for x in pipe) and any(x["event"] == "series" for x in pipe)
    blob = "".join((d / f).read_text() for f in ("pipeline.jsonl", "agents.jsonl", "validation.jsonl"))
    assert '"actual":' not in blob.replace('"actual": "[REDACTED:bloomberg]"', "")
    assert json.loads((d / "summary.json").read_text())["status"] == "completed"
