# BNY Causal RAG — Phase 1: Causal Reasoning and Empirical Validation

Duke University / BNY capstone. Phase 1 proposes signed macro-financial hypotheses, grounds them in the CauseTrace knowledge graph and historical official documents, and tests the proposed edges and paths against point-in-time market data. Every step respects what was public at each monthly decision cutoff.

**Not in Phase 1:** forecasting, allocation, and any claim of predictive or financial superiority (Phase 2). **The protected test window 2023-01 … 2026-08 is sealed.**

## What it does

```
event packet ─▶ Hypothesis Agent ─▶ CauseTrace paths (vintage Y−1) ─▶ Testing Agent ─▶ documents (< cutoff)
                                                                                     ─▶ empirical edge/path tests
                                                                                     ─▶ Supported / Contradicted / Insufficient + abstention
```

| Mechanism | Edges tested | Development-end result (2022-12) |
|---|---|---|
| M1 CPI surprise → 10y yield → IEF | surprise→yield, yield→IEF, total | **Supported**, but only at the final dev cutoff; Insufficient at training end (see LIMITATIONS) |
| M2 Credit conditions → Baa−10y spread → LQD | conditions→spread (no data), spread→LQD | **Insufficient**: no credit-conditions series; the spread edge fails its lead placebo |
| M3 Growth surprises → SPY | surprise→SPY | **Insufficient**: unstable sign, borderline pre-event placebo |

These are historical associations under registered criteria. They do not establish causation. Full tables are in [docs/DEMO_REPORT.md](docs/DEMO_REPORT.md).

## Install

```bash
git clone https://github.com/FarnooshMemari/causal-rag.git && cd causal-rag
uv sync                                     # Python 3.12, exact pins from uv.lock
```

## Run

```bash
uv run causal-rag bootstrap                 # pinned ProtoFin + CauseTrace check, fetch and hash-verify inputs, build graph libraries
CAUSAL_RAG_BLOOMBERG_XLSX="/path/to/deterministic_data2_policy_extended_COPY.xlsx" \
  uv run causal-rag import-bloomberg        # restricted workbook (team SharePoint); output stays in external/
uv run causal-rag corpus fetch              # Fed + Census (+ BLS if reachable); ~20 min, polite, resumable
uv run causal-rag corpus build
uv run causal-rag validate --month 2022-12  # empirical edge/path validation at one cutoff
uv run causal-rag run --months 2019-07,2021-05            # Phase 1 pipeline (engineering mock agents by default)
uv run causal-rag reliability               # pre-registered gates: real-model re-score + pipeline check
uv run causal-rag reliability --rerun ollama --protocols 1.2   # fresh real-model G3a/G3b (needs `ollama pull qwen3:4b`, digest-checked)
uv run causal-rag sensitivity --month 2022-12                  # exploratory regime/timing audit (classifications unchanged)
uv run causal-rag corpus fetch --bls-contact <team-contact>    # BLS retry with the contact BLS's robot policy asks for
uv run causal-rag demo && uv run python scripts/make_demo_report.py
uv run pytest -q                            # unit tests always; integration tests once bootstrap/import have run
```

- Agent provider: `configs/agents_v1.json` or `--provider`.
  - `engineering_mock` is deterministic and its output is never a finding.
  - `ollama` (`AP3_OLLAMA_URLS`) gives free local inference.
  - Paid providers refuse while the project budget is $0.
- Data that cannot be redistributed is never committed: the Bloomberg workbook and derived tables, the claim shards, raw documents and price files all live in `external/` (git-ignored).

## Layout

```
src/causal_rag/
  adapters/    protofin.py (pinned checkout, verification), causetrace.py (graph vintages, paths)
  data/        pit.py (point-in-time panel), market.py, bloomberg.py
  agents/      causal_rag_agents.py (ProtoFin AP3 agents, reused), reliability.py
  retrieval/   documents.py
  validation/  events.py, edges.py, paths.py, stats.py
  pipeline/    historical.py, demo.py, context.py
configs/       protocol, upstream pins, mechanisms, validation criteria, agents (all versioned)
docs/          ARCHITECTURE, AUDIT, METHODOLOGY, REPRODUCIBILITY, LIMITATIONS, DEMO_REPORT
outputs/       committed summaries (validation, reliability, demo); outputs/runs/ is git-ignored
```

## Status

| Area | State |
|---|---|
| Empirical validation (A) | Implemented and tested: HAC event studies, placebos, permutation, robustness, walk-forward, Holm, mediation, competing explanations |
| Documents (B) | Fed + Census built and cutoff-filtered. **BLS blocked (HTTP 403)**: Reduced-Evidence configuration |
| Agent reliability (C) | **No passing real-model evaluation.** The protocol-1.1 qwen3:4b run fails G3a and G3b. 255/331 checked hypotheses are sign-inconsistent (rule v2). Protocol 1.2 (price/yield prompt rule) is preregistered; real-model rerun with free local inference: see docs/LIMITATIONS.md |
| Logging (audit trail) | Structured JSONL per run in `outputs/logs/<run_id>/` (local, git-ignored), redacted; see [docs/LOGGING.md](docs/LOGGING.md) |
| Reproducibility (D) | Pins, SHA-256 checks, panel reproduction, ALFRED date check. Fed funds futures gap documented, not substituted |

Upstreams: ProtoFin [`androidilicious/protofin@5d845e2`](https://github.com/androidilicious/protofin/tree/5d845e2cabf33b58c185a580c287de28507f45eb) and CauseTrace [`claireoh-duke/CauseTrace@82abe0a`](https://github.com/claireoh-duke/CauseTrace/tree/82abe0ac1f816cff4b5c51a9c23fb5bd3dfab267), read-only.
