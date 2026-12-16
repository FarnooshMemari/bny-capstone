# Architecture

This repository holds seven components that were developed in separate repositories by different team members. **They are not one integrated system.** This page describes how they relate, separating connections that exist in code from connections that are only proposed or share an idea.

## Components in one sentence each

| Component | What it is |
|---|---|
| [`projects/protofin`](../projects/protofin/) | The ProtoFin prototype. It has an **LLM investment committee plus Black-Litterman allocator** for SPY/TLT (earlier direction), a deterministic macro-surprise model, a **signal harness**, and a **desk alert that forecasts the size of the next 10-year Treasury yield move** (newer direction). It also has a static site. |
| [`projects/causetrace`](../projects/causetrace/) | A Causal Graph RAG explorer over research-derived economic cause→effect claims (Garg & Fetzer), with a FastAPI backend, React UI and local Ollama LLM. |
| [`projects/causal-rag`](../projects/causal-rag/) | Phase 1 Causal RAG. It proposes signed macro-financial hypotheses, grounds them in CauseTrace paths and point-in-time documents, and tests edges against market data. It does no allocation or forecasting. |
| [`experiments/causal-rag-mvp`](../experiments/causal-rag-mvp/) | A one-event feasibility study (July 2023 retail sales) of graph-guided versus ordinary retrieval with an LLM assessor. All LLM responses are cached. |
| [`experiments/protofin-comparison`](../experiments/protofin-comparison/) | A staging snapshot of ProtoFin's `backtest` line plus a unified one-month SPY/TLT comparison of Static, Deterministic, Jev and Committee. Causal RAG is left pending. |
| [`demos/causal-rag-demo`](../demos/causal-rag-demo/) | A static research viewer with saved results, plus an offline pipeline extending causal-rag-mvp with benchmark experiments. |
| [`demos/causal-rag-demo-preview`](../demos/causal-rag-demo-preview/) | A static copy of the causal-rag-demo site (`research-benchmarks` @ `8293912`). It has no code of its own. |

## Connections

```mermaid
flowchart LR
  subgraph earlier["Earlier direction: allocation and approach comparison"]
    PFb["ProtoFin backtest line<br/>(sources/protofin/backtest @ 5d845e2)<br/>AP1 committee · AP2 Jev · AP3 Causal RAG agents · Stage 2 scoring"]
    CMP["experiments/protofin-comparison<br/>(Temp copy of the backtest line + unified_comparison)"]
    MVP["experiments/causal-rag-mvp"]
    DEMO["demos/causal-rag-demo<br/>(site + pipeline/)"]
    PREV["demos/causal-rag-demo-preview"]
  end
  subgraph kg["Knowledge graph"]
    CT["projects/causetrace @ 82abe0a"]
  end
  subgraph phase1["Causal RAG Phase 1"]
    CR["projects/causal-rag"]
  end
  subgraph newer["Newer direction: yield-move desk alert"]
    PFm["projects/protofin (main)<br/>signal harness + desk alert"]
  end

  CR -- "clones and imports at pinned commit (code)" --> PFb
  CR -- "verifies blobs, uses graph paths (code)" --> CT
  PFb -- "vendored byte-identical copy" --> CT
  CMP -. "copied without history" .-> PFb
  CMP -. "vendored copy" .-> CT
  CMP -. "vendored copy" .-> MVP
  DEMO -. "pipeline/ is an extended copy" .-> MVP
  PREV -. "static copy of site" .-> DEMO
  PFm -. "shares FOMC tone, EPU and GPR inputs; no code dependency on Causal RAG" .- PFb
```

Solid arrows are dependencies that run in code. Dotted arrows are copies or shared lineage: the code was duplicated, not called.

### Implemented connections (in code)

1. **causal-rag → ProtoFin `backtest` @ `5d845e2`.** `configs/upstreams_v1.json` pins the commit. `causal-rag bootstrap` (`src/causal_rag/adapters/protofin.py`) clones `androidilicious/protofin` from GitHub into `projects/causal-rag/external/protofin` (git-ignored), checks out the pinned commit, refuses a dirty or mismatched checkout, and imports ProtoFin's AP3 agents, corpus tools and Stage 2 scoring from there. It also runs ProtoFin's pinned-input fetcher. **That commit is not in `projects/protofin/`, which is `main`.** It is preserved here as `sources/protofin/backtest`. Bootstrap still fetches from GitHub; `bootstrap(mirror_from=…)` can point at a local clone instead.
2. **causal-rag → CauseTrace @ `82abe0a`.** Used through ProtoFin's vendored copy (`native_backtest/vendor/causetrace_82abe0a`). Bootstrap checks it blob-for-blob against upstream git blob SHAs. Graph paths are built in `src/causal_rag/adapters/causetrace.py`.
3. **ProtoFin AP3 (Causal RAG agents) → CauseTrace.** The `backtest` line vendors 9 CauseTrace files. In `experiments/protofin-comparison` all 9 are byte-identical to `projects/causetrace` (checked).
4. **ProtoFin desk alert → its own harness.** `harness/desk.py` uses the harness plugins (`treasury_yields`, `uncertainty`, `fomc_tone`, `kalshi_fed`, `desk_sources`) and writes hash-chained records to `site/data/desk/records/`. It does **not** call CauseTrace or Causal RAG.

### Duplicated or overlapping implementations

| What | Copies | Which one to use, and for what |
|---|---|---|
| ProtoFin `backtest` line (`native_backtest/`, `stage2/`, `mvp/`) | `sources/protofin/backtest` (original history) and `experiments/protofin-comparison/` (copy, about 90% byte-identical) | Use `sources/protofin/backtest` to see who wrote what and as the commit causal-rag pins. Use `experiments/protofin-comparison/` to run the unified SPY/TLT comparison, which exists only there. |
| One-month approach comparison | `level_playing_field/` on `sources/protofin/level-playing-field` (SPY/TLT and three-fund) and `unified_comparison/` in `experiments/protofin-comparison` (SPY/TLT, common Ω, five slots, Causal RAG pending) | Separate implementations that share `collect_1m.py`. Their results are not interchangeable: covariance, Ω and bounds differ. Both were last changed on 2026-10-30 and were developed in parallel; neither is recorded as replacing the other. |
| AP3 Causal RAG agents | `native_backtest/ap3/` (three-asset, used by causal-rag) and `native_backtest/ap3_spytlt/` (SPY/TLT fork, Temp only, **never run with a model**) | `ap3/` is the baseline. `ap3_spytlt/` is an unvalidated fork. |
| causal-rag-mvp code | `experiments/causal-rag-mvp/`, `demos/causal-rag-demo/pipeline/` (127 files identical, 5 modified, benchmark modules added) and `experiments/protofin-comparison/native_backtest/vendor/causal-rag-mvp_389f826/` (13-file subset, identical) | Use `experiments/causal-rag-mvp` for the original one-event study and its exact reproduction. Use `demos/causal-rag-demo/pipeline` for the benchmark and three-method experiments. |
| CauseTrace code | `projects/causetrace/` and vendored copies inside the ProtoFin `backtest` line | `projects/causetrace` is the maintained original. |
| Causal RAG demo site | `demos/causal-rag-demo/` and `demos/causal-rag-demo-preview/` (11 of 12 files identical; the preview adds `.nojekyll`) | Same content. The preview repository exists only to publish that version, because the original repository's Pages site still serves its older `main`. |
| Deterministic model | `projects/protofin/deterministic-model/` (as merged into `main`), `sources/protofin/deterministic-model` (20 later commits), Stage 2's Ridge "DET" in the comparison | Different stages of the same idea. The comparison's DET runs Stage 2's procedure on the committed `stage2/data` panel, not `deterministic-model/`. |
| ProtoFin static site | `projects/protofin/site/` (main) and `experiments/protofin-comparison/site/` (older copy plus `unified.html`) | `projects/protofin/site/` is current. Use the comparison copy only for `unified.html`. |

### Proposed or conceptual, not implemented

- **Causal RAG as an allocation input.** The `backtest` line ran AP3 as an exploratory "approach 3" on a 95-month qwen3:4b run, but its reliability gates failed (`projects/causal-rag/docs/LIMITATIONS.md`). In the unified comparison the Causal RAG slot is **pending**: `unified_comparison/causal_record_export.py` will accept records only with a passed gate report, and none exists.
- **Causal RAG or CauseTrace feeding the desk alert.** There is no code path between them. The desk alert's candidate signals are listed in `projects/protofin/config/desk.json`.
- **A single end-to-end pipeline** across these folders does not exist. Each component has its own dependencies and entry points.

## Data flow at a glance

| Component | Main inputs | Main outputs (committed) |
|---|---|---|
| ProtoFin main: committee | yfinance prices, EPU and GPR indexes, FOMC statements, OpenAI or in-browser model | `site/data/signals.json`, `site/data/runs/*.json`, `research/out/` |
| ProtoFin main: desk alert | FRED series (yields, VIX, CPI), Yahoo Finance (MOVE, used in memory and not stored), Kalshi Fed-meeting markets, EPU and GPR indexes, FOMC statement tone | `site/data/desk/` (records chained by hash), `data/store/`, `data/registry/` |
| ProtoFin main: deterministic model | **Bloomberg workbook** (restricted), FRED and Yahoo series | `deterministic-model/deterministic_mvp/outputs/` |
| CauseTrace | `data/macro_claims.parquet` and a FAISS index (both built by you from Garg & Fetzer data), Ollama `qwen3:4b` | Interactive UI; `evaluation/` reports |
| causal-rag | Pinned ProtoFin checkout and pinned inputs, **Bloomberg workbook**, Fed/Census/BLS documents | `outputs/validation/`, `outputs/reliability/`, `outputs/demo/`, `docs/DEMO_REPORT.md` |
| causal-rag-mvp | Cached raw documents (`data/raw`), cached LLM responses (`cache/`) | `outputs/` (reproduced exactly from cache) |
| protofin-comparison | Committed Stage 2 panels (Bloomberg-derived z-scores), pinned price files fetched from GitHub, saved Jev and Committee signals | `unified_comparison/out/`, `site/data/unified.json` |
| causal-rag-demo | Saved `results.json` and `artifacts/` | Static pages |
