"""CLI: python -m crag.cli {verify-refs|fetch|retrieve|assess|evaluate|report|all}"""
import argparse
import json

from . import assess, evaluate, fetch, llm, report, retrieval, verify_refs


def main():
    p = argparse.ArgumentParser(description="Causal RAG feasibility MVP")
    p.add_argument("step", choices=["verify-refs", "fetch", "retrieve", "assess", "evaluate", "report", "all"])
    p.add_argument("--refresh", action="store_true", help="re-download sources (default: use cached raw files)")
    a = p.parse_args()
    steps = ["verify-refs", "fetch", "retrieve", "assess", "evaluate", "report"] if a.step == "all" else [a.step]
    for s in steps:
        print(f"\n=== {s} ===")
        if s == "verify-refs":
            verify_refs.run()
        elif s == "fetch":
            fetch.run(refresh=a.refresh)
        elif s == "retrieve":
            retrieval.run()
        elif s == "assess":
            assess.run()
        elif s == "evaluate":
            m = evaluate.run()
            print(json.dumps({k: m[k] for k in ("controls", "llm_blocked") if k in m}, indent=1))
        elif s == "report":
            report.run()
    print(f"\nuncached LLM calls this run: {llm.stats()}")


if __name__ == "__main__":
    main()
