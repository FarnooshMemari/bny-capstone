"""Structured JSONL audit trail.

One run = one folder `outputs/logs/<run_id>/` (git-ignored: logs stay local):

    pipeline.jsonl    data, provenance, PIT filtering, KG, documents, decisions
    agents.jsonl      Hypothesis / Testing Agent turns, tool calls, model ids, tokens, citations, errors
    validation.jsonl  regressions, uncertainty, placebos, robustness, walk-forward, classifications
    errors.jsonl      every exception (also when the run fails)
    summary.json      counts, status, durations, tokens/cost, pins, config hashes, code commit
    hypotheses/<id>.json   structured record of each hypothesis and its final assessment

Every line has run_id, ts_utc, stream, stage, event, status, duration_s (when timed), decision_month and the
relevant hypothesis/path/test ids. Logging only reads values: with no active run, every call is a no-op, so it
cannot change results. Redaction removes secrets, restricted Bloomberg values, document text, prompts and e-mail
addresses before anything is written.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import re
import subprocess
import time
import traceback
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from causal_rag.config import CONFIGS, OUTPUTS, ROOT

STREAMS = ("pipeline", "agents", "validation", "errors")
_RUN: contextvars.ContextVar = contextvars.ContextVar("causal_rag_run", default=None)

SECRET_KEYS = re.compile(r"(secret|password|passwd|authorization|api[_-]?key|access[_-]?key|bearer|^token$|_token$|^hf_token$|cookie)", re.I)
SECRET_VALUES = re.compile(r"(gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|Bearer\s+\S+)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
BLOOMBERG_KEYS = {"actual", "consensus", "consensus_median", "surprise", "actual_first", "survey_median", "survey_average",
                  "survey_high", "survey_low", "median", "average", "std_dev", "px_settle", "policy_3m", "policy_6m"}
CONTENT_KEYS = {"text", "excerpt", "quote", "content", "raw", "raw_text", "system", "user", "prompt", "explanation", "invalid_reply"}


def _digest(v: Any) -> dict:
    s = v if isinstance(v, str) else json.dumps(v, default=str, sort_keys=True)
    return {"redacted": "content", "sha256": hashlib.sha256(s.encode()).hexdigest(), "chars": len(s)}


def redact(obj: Any, key: str = "") -> Any:
    k = key.lower()
    if k and SECRET_KEYS.search(k):
        return "[REDACTED:secret]"
    if k in BLOOMBERG_KEYS:
        return "[REDACTED:bloomberg]"
    if k in CONTENT_KEYS and obj is not None:
        return _digest(obj)
    if isinstance(obj, dict):
        return {str(kk): redact(vv, str(kk)) for kk, vv in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return EMAIL.sub("[REDACTED:email]", SECRET_VALUES.sub("[REDACTED:secret]", obj))
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return None if not np.isfinite(obj) else float(obj)
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    return obj


def _git() -> dict:
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
        return {"commit": c, "dirty": dirty}
    except Exception:
        return {"commit": None, "dirty": None}


class RunLog:
    def __init__(self, command: str, args: Optional[dict] = None, root: Path | None = None, run_id: str | None = None):
        self.run_id = run_id or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:6]
        self.dir = (root or OUTPUTS / "logs") / self.run_id
        (self.dir / "hypotheses").mkdir(parents=True, exist_ok=True)
        self.command, self.args = command, args or {}
        self.t0 = time.time()
        self.started = pd.Timestamp.now(tz="UTC").isoformat()
        self.counts: Counter = Counter()
        self.status_counts: Counter = Counter()
        self.tokens = Counter()
        self.cost_usd: Optional[float] = 0.0
        self.months: set = set()
        self.decisions: Counter = Counter()
        self.artifacts = 0
        self._fh = {s: (self.dir / f"{s}.jsonl").open("a", encoding="utf-8") for s in STREAMS}

    def event(self, stream: str, stage: str, event: str, status: str = "ok", **fields) -> dict:
        rec = {"run_id": self.run_id, "ts_utc": pd.Timestamp.now(tz="UTC").isoformat(), "stream": stream, "stage": stage, "event": event,
               "status": status, **redact(fields)}
        self._fh[stream].write(json.dumps(rec, default=str, allow_nan=False) + "\n")
        self._fh[stream].flush()
        self.counts[(stream, stage)] += 1
        self.status_counts[status] += 1
        if fields.get("decision_month"):
            self.months.add(fields["decision_month"])
        return rec

    def artifact(self, name: str, obj: Any) -> Path:
        p = self.dir / "hypotheses" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', name)}.json"
        p.write_text(json.dumps(redact(obj), indent=1, default=str, allow_nan=False))
        self.artifacts += 1
        return p

    def add_usage(self, usage: Optional[dict], usd: Optional[float] = None) -> None:
        for k, v in (usage or {}).items():
            if isinstance(v, (int, float)):
                self.tokens[k] += v
        if usd is not None and self.cost_usd is not None:
            self.cost_usd += float(usd)

    def close(self, status: str, error: Optional[str] = None) -> dict:
        pins = json.loads((CONFIGS / "upstreams_v1.json").read_text())
        summary = {"run_id": self.run_id, "command": self.command, "args": redact(self.args), "status": status, "error": error,
                   "started_utc": self.started, "finished_utc": pd.Timestamp.now(tz="UTC").isoformat(), "duration_s": round(time.time() - self.t0, 3),
                   "code": _git(), "upstreams": {"protofin": pins["protofin"]["commit"], "causetrace": pins["causetrace"]["commit"]},
                   "configs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(CONFIGS.glob("*.json"))},
                   "events": {f"{s}/{g}": n for (s, g), n in sorted(self.counts.items())}, "status_counts": dict(self.status_counts),
                   "errors": self.counts_stream("errors"), "decision_months": sorted(self.months), "decisions": dict(self.decisions),
                   "hypothesis_artifacts": self.artifacts, "tokens": dict(self.tokens), "cost_usd": self.cost_usd,
                   "files": [f"{s}.jsonl" for s in STREAMS] + ["summary.json", "hypotheses/"]}
        for fh in self._fh.values():
            fh.close()
        (self.dir / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
        return summary

    def counts_stream(self, stream: str) -> int:
        return sum(n for (s, _), n in self.counts.items() if s == stream)


def current() -> Optional[RunLog]:
    return _RUN.get()


def log(stream: str, stage: str, event: str, status: str = "ok", **fields) -> None:
    r = _RUN.get()
    if r is not None:
        r.event(stream, stage, event, status, **fields)


def error(stage: str, event: str, exc: BaseException, **fields) -> None:
    r = _RUN.get()
    if r is not None:
        r.event("errors", stage, event, "error", error_type=type(exc).__name__, message=str(exc)[:2000],
                traceback=traceback.format_exc()[-4000:], **fields)


@contextlib.contextmanager
def run(command: str, args: Optional[dict] = None, root: Path | None = None):
    r = RunLog(command, args, root)
    token = _RUN.set(r)
    r.event("pipeline", "run", "start", command=command, args=args or {})
    try:
        yield r
    except BaseException as e:
        error("run", "failed", e)
        r.event("pipeline", "run", "end", "error")
        r.close("failed", f"{type(e).__name__}: {e}")
        _RUN.reset(token)
        raise
    r.event("pipeline", "run", "end")
    r.close("completed")
    _RUN.reset(token)


@contextlib.contextmanager
def stage(stage_name: str, event: str, stream: str = "pipeline", **fields):
    """Times a block; logs ok with duration, or the exception (to errors.jsonl and the stream) and re-raises."""
    t0 = time.time()
    try:
        yield
    except Exception as e:
        error(stage_name, event, e, duration_s=round(time.time() - t0, 3), **fields)
        log(stream, stage_name, event, "error", duration_s=round(time.time() - t0, 3), **fields)
        raise
    log(stream, stage_name, event, "ok", duration_s=round(time.time() - t0, 3), **fields)
