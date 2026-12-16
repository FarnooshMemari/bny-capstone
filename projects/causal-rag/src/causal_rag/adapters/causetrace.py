"""CauseTrace knowledge-graph adapter (read-only, version-pinned).

Graph vintages are built by ProtoFin's `graph_vintage.build_vintage` on CauseTrace's own GraphStore
(vintage = decision year - 1; claims mentioning later years or episodes removed). Paths come from
CauseTrace's `find_paths` and literature support from its edge evidence, both unchanged.
Nothing here modifies the graph team's code or data.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Dict, List

import pandas as pd

from causal_rag.adapters.protofin import protofin
from causal_rag.config import assert_not_sealed


@lru_cache(maxsize=None)
def vintage(year: int):
    return protofin().graph_vintage.build_vintage(year)


def vintage_for_cutoff(cutoff) -> int:
    t = pd.Timestamp(cutoff)
    assert_not_sealed(t, "graph vintage")
    return int(t.year) - 1


def _ct():
    import causetrace.evidence as ev
    import causetrace.paths as paths
    return ev, paths


def node_status(year: int, concepts: List[str]) -> Dict[str, dict]:
    v = vintage(year)
    g = v.store.graph
    return {c: {"present": c in g, "degree": int(g.degree(c)) if c in g else 0} for c in concepts}


def paths_between(year: int, sources: List[str], targets: List[str], max_hops: int = 3, max_paths: int = 25) -> List[dict]:
    """CauseTrace bounded path search for every (source, target) pair present in the vintage."""
    pf = protofin()
    ev, paths = _ct()
    v = vintage(year)
    g = v.store.graph
    out = []
    for s in sources:
        for t in targets:
            if s == t or s not in g or t not in g:
                continue
            res = paths.find_paths(v.store, s, t, max_hops=max_hops, max_paths=max_paths, time_limit_s=pf.library.NO_TIME_LIMIT_S)
            for p in res["paths"]:
                out.append({"path": p, "hops": len(p) - 1, **pf.library.path_support(v, p)})
    return out


def edge_evidence(year: int, source: str, target: str, limit: int = 10) -> dict:
    ev, _ = _ct()
    v = vintage(year)
    if not v.store.has_edge(source, target):
        return {"edge": [source, target], "present": False}
    return {"edge": [source, target], "present": True, **ev.edge_evidence(v.store, source, target, limit=limit)}


def confirm_mechanism(mech: dict, year: int) -> dict:
    """Do the mechanism's KG concepts exist, and does the graph vintage hold pathways for each edge?"""
    kg = mech["kg"]
    out = {"vintage_year": year, "nodes": {role: node_status(year, cs) for role, cs in kg.items() if cs}, "edges": {}}
    for e in mech["edges"]:
        ps = paths_between(year, kg[e["kg_from"]], kg[e["kg_to"]]) if kg.get(e["kg_from"]) and kg.get(e["kg_to"]) else []
        direct = [p for p in ps if p["hops"] == 1]
        out["edges"][e["id"]] = {"n_paths": len(ps), "n_direct": len(direct),
                                 "max_distinct_papers": max((p["distinct_papers"] for p in ps), default=0),
                                 "example_paths": [p["path"] for p in sorted(ps, key=lambda p: (-p["distinct_papers"], p["hops"]))[:3]],
                                 "kg_supported": bool(ps)}
    out["all_edges_in_graph"] = all(v["kg_supported"] for v in out["edges"].values())
    return out
