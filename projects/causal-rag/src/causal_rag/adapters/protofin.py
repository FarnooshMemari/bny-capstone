"""ProtoFin integration adapter.

ProtoFin is reused, not copied: `bootstrap()` checks the repository out at the pinned commit into
external/protofin (git-ignored), verifies the commit and the vendored CauseTrace blobs, then runs
ProtoFin's own fetcher (`stage2/scoring/fetch_pinned_inputs.py`) for every pinned manifest and its
own library builder. `protofin()` returns imported ProtoFin modules from that verified checkout.
"""
from __future__ import annotations

import importlib
import logging
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from causal_rag.config import ROOT, load_config

log = logging.getLogger(__name__)


class UpstreamError(RuntimeError):
    pass


def pins() -> dict:
    return load_config("upstreams_v1.json")


def checkout_dir() -> Path:
    return ROOT / pins()["protofin"]["checkout_dir"]


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def head_commit(path: Path | None = None) -> str:
    return _git("rev-parse", "HEAD", cwd=path or checkout_dir())


def verify_checkout() -> dict:
    """Hard stop unless the checkout is exactly the pinned commit with a clean tracked tree."""
    p = pins()
    d = checkout_dir()
    if not (d / ".git").exists():
        raise UpstreamError(f"{d} missing: run `causal-rag bootstrap`")
    got = head_commit(d)
    if got != p["protofin"]["commit"]:
        raise UpstreamError(f"ProtoFin checkout is at {got}, pinned {p['protofin']['commit']}")
    dirty = _git("status", "--porcelain", "--untracked-files=no", cwd=d)
    if dirty:
        raise UpstreamError(f"ProtoFin checkout has modified tracked files:\n{dirty}")
    ct = p["causetrace"]
    listing = _git("ls-tree", "-r", "HEAD", f"{ct['vendored_in_protofin']}/causetrace", cwd=d).splitlines()
    blobs = {line.split()[3].split(ct["vendored_in_protofin"] + "/", 1)[1]: line.split()[2] for line in listing}
    mismatched = {f: (blobs.get(f), sha) for f, sha in ct["git_blob_sha"].items() if blobs.get(f) != sha}
    if mismatched:
        raise UpstreamError(f"vendored CauseTrace differs from upstream {ct['commit'][:7]}: {mismatched}")
    return {"protofin_commit": got, "causetrace_commit": ct["commit"], "causetrace_files_verified": len(ct["git_blob_sha"])}


def bootstrap(mirror_from: str | None = None, fetch_inputs: bool = True, build_libraries: bool = True) -> dict:
    p = pins()["protofin"]
    d = checkout_dir()
    d.parent.mkdir(parents=True, exist_ok=True)
    if not (d / ".git").exists():
        src = mirror_from or f"https://github.com/{p['repo']}.git"
        log.info("cloning %s into %s", src, d)
        _git("clone", "--quiet", "--no-checkout", src, str(d))
        if mirror_from:
            _git("remote", "set-url", "origin", f"https://github.com/{p['repo']}.git", cwd=d)
    try:
        _git("cat-file", "-e", p["commit"] + "^{commit}", cwd=d)
    except subprocess.CalledProcessError:
        _git("fetch", "--quiet", "origin", p["commit"], cwd=d)
    _git("-c", "advice.detachedHead=false", "checkout", "--quiet", p["commit"], cwd=d)
    report = verify_checkout()
    if fetch_inputs:
        for m in p["pinned_input_manifests"]:
            r = subprocess.run([sys.executable, "stage2/scoring/fetch_pinned_inputs.py", "--manifest", m["manifest"], "--out", m["out"]],
                               cwd=d, capture_output=True, text=True)
            log.info(r.stdout.strip())
            if r.returncode != 0:
                raise UpstreamError(f"pinned-input verification failed for {m['manifest']}:\n{r.stdout}\n{r.stderr}")
        report["pinned_manifests_verified"] = len(p["pinned_input_manifests"])
    if build_libraries:
        r = subprocess.run([sys.executable, "-m", "native_backtest.scripts.build_ap3_libraries"], cwd=d, capture_output=True, text=True)
        if r.returncode != 0:
            raise UpstreamError(f"ProtoFin library build failed:\n{r.stderr[-2000:]}")
        report["graph_libraries_built"] = True
    return report


def ensure_importable() -> Path:
    d = checkout_dir()
    if not (d / "native_backtest").exists():
        raise UpstreamError(f"{d} missing: run `causal-rag bootstrap`")
    for extra in (d, d / "stage2" / "scoring"):
        if str(extra) not in sys.path:
            sys.path.insert(0, str(extra))
    return d


def available() -> bool:
    try:
        verify_checkout()
        return True
    except (UpstreamError, subprocess.CalledProcessError, FileNotFoundError):
        return False


_MODULES = {
    "hypothesis_agent": "native_backtest.ap3.hypothesis_agent",
    "testing_agent": "native_backtest.ap3.testing_agent",
    "tools": "native_backtest.ap3.tools",
    "runner": "native_backtest.ap3.runner",
    "graph_vintage": "native_backtest.ap3.graph_vintage",
    "library": "native_backtest.ap3.library",
    "mediators": "native_backtest.ap3.mediators",
    "mediator_data": "native_backtest.ap3.mediator_data",
    "evidence_pool": "native_backtest.ap3.evidence_pool",
    "corpus": "native_backtest.ap3.corpus",
    "fomc_calendar": "native_backtest.ap3.fomc_calendar",
    "llm_client": "native_backtest.ap3.llm_client",
    "reliability": "native_backtest.ap3.reliability",
    "engineering_mock": "native_backtest.ap3.engineering_mock",
    "protocol": "native_backtest.ap3.protocol",
}


def protofin() -> SimpleNamespace:
    """ProtoFin's AP3 modules, imported from the verified pinned checkout."""
    verify_checkout()
    ensure_importable()
    return SimpleNamespace(**{k: importlib.import_module(v) for k, v in _MODULES.items()})


def stage2():
    ensure_importable()
    return importlib.import_module("stage2_backtest")
