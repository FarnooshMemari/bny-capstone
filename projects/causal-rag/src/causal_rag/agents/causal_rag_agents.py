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


def out_dir(variant: str, provider: str, protocol: str = "1.1") -> Path:
    suffix = "" if protocol == "1.1" else f"__p{protocol}"
    return OUTPUTS / "runs" / "agents" / f"{variant}__{provider}{suffix}"


@contextlib.contextmanager
def _redirected(replay, protocol: str = "1.1"):
    original = replay.out_dir
    replay.out_dir = lambda v, p: out_dir(v, p, protocol)
    try:
        yield
    finally:
        replay.out_dir = original


def run_months(months: List[str], variant: str | None = None, provider: str | None = None, workers: int = 1,
               allow_incomplete_corpus: bool = False, protocol: str | None = None) -> Dict[str, dict]:
    cfg = agent_config()
    variant = variant or cfg["variant"]
    provider = provider or cfg["provider"]
    for m in months:
        if f"{m}-01" >= str(sealed_from().date()):
            raise SealedWindowError(f"agent month {m} is in the protected test window")
    if variant not in cfg["allowed_variants"]:
        raise ValueError(f"variant {variant} not in {cfg['allowed_variants']}")
    from causal_rag.agents.protocol_v12 import applied
    protocol = protocol or cfg.get("protocol", "1.1")
    replay = _replay()
    with applied(protocol) as proto, _redirected(replay, protocol):
        recs = replay.run_agents(variant, provider, months, workers, allow_incomplete_corpus)
    for r in recs.values():
        r["is_mock"] = provider in MOCK_PROVIDERS or bool(r.get("engineering_mock"))
        r["agent_protocol"] = proto
    return recs


def packets() -> Dict[str, dict]:
    return _replay().load_packets()
