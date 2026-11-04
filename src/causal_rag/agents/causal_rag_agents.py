"""Hypothesis Agent and Testing Agent, reused from ProtoFin AP3 (protocol 1.1) without modification.

`run_months` calls ProtoFin's own replay loop (`ap3_dev_replay.run_agents`): frozen v2 event packets
(hash-checked), year-filtered CauseTrace vintages and pathway libraries, the Testing Agent with the
causal-rag-mvp assessor, balanced BM25 retrieval, mediator tests and rubric, and the evidence-pool
variant. Only the output folder is redirected into this repository's outputs/ (git-ignored).

Providers (configs/agents_v1.json): `engineering_mock` (deterministic; CI and development; never a result),
`ollama` (free local model), and ProtoFin's paid providers, which refuse to run while the project budget is $0.
"""
from __future__ import annotations

import contextlib
import importlib
import json
from pathlib import Path
from typing import Dict, List

from causal_rag.adapters.protofin import protofin
from causal_rag.config import OUTPUTS, SealedWindowError, load_config, sealed_from

MOCK_PROVIDERS = {"engineering_mock"}


def agent_config() -> dict:
    return load_config("agents_v1.json")


def _replay():
    protofin()
    return importlib.import_module("native_backtest.scripts.ap3_dev_replay")


def out_dir(variant: str, provider: str) -> Path:
    return OUTPUTS / "runs" / "agents" / f"{variant}__{provider}"


@contextlib.contextmanager
def _redirected(replay):
    original = replay.out_dir
    replay.out_dir = out_dir
    try:
        yield
    finally:
        replay.out_dir = original


def run_months(months: List[str], variant: str | None = None, provider: str | None = None, workers: int = 1,
               allow_incomplete_corpus: bool = False) -> Dict[str, dict]:
    cfg = agent_config()
    variant = variant or cfg["variant"]
    provider = provider or cfg["provider"]
    for m in months:
        if f"{m}-01" >= str(sealed_from().date()):
            raise SealedWindowError(f"agent month {m} is in the protected test window")
    if variant not in cfg["allowed_variants"]:
        raise ValueError(f"variant {variant} not in {cfg['allowed_variants']}")
    replay = _replay()
    with _redirected(replay):
        recs = replay.run_agents(variant, provider, months, workers, allow_incomplete_corpus)
    for r in recs.values():
        r["is_mock"] = provider in MOCK_PROVIDERS or bool(r.get("engineering_mock"))
    return recs


def packets() -> Dict[str, dict]:
    return _replay().load_packets()
