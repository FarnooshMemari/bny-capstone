"""AP3 agent protocol overlays (configs/protocol_1_2_preregistration.json).

Protocol 1.1 is ProtoFin's, unchanged. Protocol 1.2 inserts one rule (price vs yield sign conventions) into the
Hypothesis Agent's system prompt at runtime and gives the run its own fingerprint, so ProtoFin's replay never
reuses 1.1 records or cached model replies for a 1.2 run (the system prompt is part of the cache key).
"""
from __future__ import annotations

import contextlib
import hashlib

from causal_rag.config import load_config

PROTOCOLS = ("1.1", "1.2")
ANCHOR = "\n\nTools:\n{tools}"


def registration() -> dict:
    return load_config("protocol_1_2_preregistration.json")


def system_prompt_12(base: str) -> str:
    rule = registration()["change"]["new_rule_7"]
    if ANCHOR not in base:
        raise RuntimeError("Hypothesis Agent SYSTEM prompt changed upstream; protocol 1.2 overlay no longer applies")
    return base.replace(ANCHOR, "\n" + rule.replace("{", "{{").replace("}", "}}") + ANCHOR, 1)


@contextlib.contextmanager
def applied(version: str):
    if version not in PROTOCOLS:
        raise ValueError(f"protocol {version} not in {PROTOCOLS}")
    if version == "1.1":
        yield {"protocol": "1.1", "overlay": None}
        return
    from causal_rag.adapters.protofin import protofin
    pf = protofin()
    ha, proto = pf.hypothesis_agent, pf.protocol
    base_system, base_fp, base_ver = ha.SYSTEM, proto.fingerprint, proto.PROTOCOL_VERSION
    new_system = system_prompt_12(base_system)
    fp = hashlib.sha256((base_fp() + "|1.2|" + new_system).encode()).hexdigest()[:16]
    ha.SYSTEM, proto.PROTOCOL_VERSION = new_system, "1.2"
    proto.fingerprint = lambda: fp
    try:
        yield {"protocol": "1.2", "fingerprint": fp, "base_fingerprint": base_fp(), "system_sha256": hashlib.sha256(new_system.encode()).hexdigest()}
    finally:
        ha.SYSTEM, proto.fingerprint, proto.PROTOCOL_VERSION = base_system, base_fp, base_ver
