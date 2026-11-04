"""causal-rag command line. Every command works on training/development data only; the protected window is sealed."""
from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import warnings
from pathlib import Path


import contextlib
import os


@contextlib.contextmanager
def _cwd(path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def _print(obj) -> None:
    print(json.dumps(obj, indent=1, default=str))


def main(argv=None) -> int:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ap = argparse.ArgumentParser(prog="causal-rag", description=__doc__)
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bootstrap", help="check out pinned ProtoFin, verify CauseTrace, fetch + hash-verify pinned inputs, build graph libraries")
    b.add_argument("--mirror-from", help="clone from a local ProtoFin clone instead of GitHub (the pinned commit is still verified)")
    i = sub.add_parser("import-bloomberg", help="build the release-event table from the restricted workbook (stays in external/)")
    i.add_argument("--xlsx", type=Path)
    c = sub.add_parser("corpus", help="official-document corpus via ProtoFin's fetcher/builder")
    c.add_argument("action", choices=["fetch", "build", "status"])
    c.add_argument("--families", default="")
    c.add_argument("--bls-contact", default=None, help="e-mail/URL for BLS's robot policy; retries only the BLS families")
    v = sub.add_parser("validate", help="empirical edge/path validation at one decision month's cutoff")
    v.add_argument("--month", default="2022-12")
    se = sub.add_parser("sensitivity", help="exploratory regime/timing/influence audit of a mechanism (does not change classifications)")
    se.add_argument("--month", default="2022-12")
    se.add_argument("--mechanism", default="M1")
    r = sub.add_parser("run", help="Phase 1 pipeline for decision months")
    r.add_argument("--months", required=True, help="comma-separated YYYY-MM (training/development only)")
    r.add_argument("--provider")
    r.add_argument("--variant")
    r.add_argument("--protocol", choices=["1.1", "1.2"])
    rl = sub.add_parser("reliability", help="reliability gates: real-model re-score + pipeline check; --rerun runs a real model")
    rl.add_argument("--rerun", choices=["ollama"], help="fresh real-model G3a/G3b on this machine (free local inference)")
    rl.add_argument("--protocols", default="1.2")
    rl.add_argument("--skip-g3b", action="store_true")
    d = sub.add_parser("demo", help="full development-period demonstration")
    d.add_argument("--provider", default="engineering_mock")
    d.add_argument("--months", default="")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    from causal_rag import audit
    if a.cmd in ("validate", "run", "reliability", "demo", "import-bloomberg", "bootstrap", "corpus", "sensitivity"):
        with audit.run(a.cmd, {k: v for k, v in vars(a).items() if k != "verbose"}) as r:
            print(f"run_id {r.run_id}  logs: {r.dir}", file=sys.stderr)
            if a.cmd in ("validate", "run", "demo", "sensitivity"):
                from causal_rag.pipeline.context import log_provenance
                log_provenance()
            return _dispatch(a)
    return _dispatch(a)


def _dispatch(a) -> int:
    if a.cmd == "bootstrap":
        from causal_rag.adapters.protofin import bootstrap
        _print(bootstrap(mirror_from=a.mirror_from))
    elif a.cmd == "import-bloomberg":
        from causal_rag.data import bloomberg
        s = bloomberg.build(a.xlsx)
        _print({"panel_check": s["panel_check"], "events_file": s["events_file"], "alfred_check": bloomberg.check_release_dates()})
    elif a.cmd == "corpus":
        from causal_rag.adapters.protofin import checkout_dir, verify_checkout
        from causal_rag.retrieval.documents import ingestion_status
        if a.action == "status":
            _print(ingestion_status())
            return 0
        verify_checkout()
        if a.action == "fetch" and a.bls_contact:
            from causal_rag.retrieval.documents import fetch_bls
            with _cwd(checkout_dir()):
                return fetch_bls(a.bls_contact) or 0
        mod = {"fetch": "native_backtest.scripts.ap3_corpus_fetch", "build": "native_backtest.scripts.ap3_corpus_build"}[a.action]
        args = [sys.executable, "-m", mod] + (["--families", a.families] if a.families and a.action == "fetch" else [])
        return subprocess.run(args, cwd=checkout_dir()).returncode
    elif a.cmd == "validate":
        from causal_rag.config import OUTPUTS
        from causal_rag.pipeline import context as cx
        res = cx.validator().run(cx.cutoff(a.month))
        out = OUTPUTS / "validation" / f"validation_{a.month}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1, default=str))
        _print({m: {"path": M["path_classification"], "edges": {k: t.get("classification") for k, t in M["tests"].items()}}
                for m, M in res["mechanisms"].items()} | {"written": str(out)})
    elif a.cmd == "sensitivity":
        from causal_rag.config import OUTPUTS
        from causal_rag.pipeline import context as cx
        from causal_rag.validation.sensitivity import audit_mechanism
        res = audit_mechanism(cx.event_data(), cx.mechanisms()["mechanisms"][a.mechanism], cx.cutoff(a.month))
        out = OUTPUTS / "validation" / f"sensitivity_{a.mechanism}_{a.month}.json"
        out.write_text(json.dumps(res, indent=1, default=str))
        _print({"written": str(out), "status": res["status"]})
    elif a.cmd == "run":
        from causal_rag.pipeline.historical import run_month
        for m in a.months.split(","):
            r = run_month(m.strip(), a.variant, a.provider, a.protocol)
            _print({"month": m, "hypotheses": [{"id": h["hypothesis"]["hypothesis_id"], "assessment": h["assessment"]} for h in r["hypotheses"]]})
    elif a.cmd == "reliability" and a.rerun:
        from causal_rag.agents.reliability import real_model_rerun
        r = real_model_rerun(a.rerun, tuple(a.protocols.split(",")), g3b=not a.skip_g3b)
        _print({p: {"verdict": v["verdict"], **{g: v[g]["checks"] for g in ("G3a", "G3b") if g in v}} for p, v in r["runs"].items()})
        return 0
    elif a.cmd == "reliability":
        from causal_rag.agents.reliability import report
        r = report()
        _print({"real_model": {"verdict": r["real_model"]["verdict"], "G3b": r["real_model"]["G3b_rescored"]["checks"], "G3a": r["real_model"]["G3a_recorded"]["checks"],
                               "sign_consistency": r["real_model"]["phase1_checks"]["sign_consistency"]},
                "engineering_mock": {"pass": r["engineering_mock_pipeline_check"]["pass"], "meaning": r["engineering_mock_pipeline_check"]["meaning"]}})
    elif a.cmd == "demo":
        from causal_rag.pipeline.demo import run
        rep = run(a.provider, [m for m in a.months.split(",") if m] or None)
        _print({k: {"executed": v["executed"], **({"error": v["error"]} if not v["executed"] else {})} for k, v in rep["components"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
