# Audit of existing systems (2026-11-04)

Sources: ProtoFin `backtest` @ `5d845e2`, CauseTrace `main` @ `82abe0a` (upstream HEAD; identical to ProtoFin's vendored copy), the team Bloomberg workbook.

## Reused unchanged

| Component | Where | Evidence it works |
|---|---|---|
| Hypothesis Agent, Testing Agent, tools, rubric (protocol 1.1) | `native_backtest/ap3/` | ProtoFin AP3 tests pass here (59 passed, 1 skipped), including the oracle that scores G3b 30/30 |
| Graph vintages and pathway libraries | `ap3/graph_vintage.py`, `ap3/library.py` | Byte-identical rebuild check passes |
| CauseTrace GraphStore, `find_paths`, edge evidence | vendored `causetrace_82abe0a` | 7 files match upstream git blobs |
| Pinned-input fetcher and manifests | `stage2/scoring/fetch_pinned_inputs.py` | 22/22 inputs hash-verified |
| Price splice, decision calendar | `stage2/scoring/stage2_backtest.py` | Used as is |
| Mediator series with ALFRED-aware availability | `ap3/mediator_data.py` | Used as is |
| Official-document fetcher and builder | `scripts/ap3_corpus_fetch.py`, `ap3_corpus_build.py` | 474 Fed + Census documents re-fetched; 0 build errors; PIT audit passes |
| Reliability gates and G3b scorer | `config/ap3_reliability_gates_v1.json`, `scripts/ap3_g3b_fixtures.py` | Re-score of the qwen3 bundle matches the recorded result exactly |

## Modified or wrapped (in this repo, without editing upstream)

| Need | Change |
|---|---|
| Agent outputs must not be written into ProtoFin's tracked tree | Replay and G3b output folders redirected into `outputs/` |
| Bloomberg surprises existed only as a monthly panel | Event-level table rebuilt with ProtoFin's notebook rule; reproduces the canonical panel exactly |
| Corpus build needs TLT prices for ProtoFin's calendar | `native_data_manifest_v1.json` added to the bootstrap manifests |
| Document cutoffs | Extra assertion layer on top of ProtoFin's `eligible`, canaries excluded, sealed-window guard |

## Missing (built here)

| Gap | Built |
|---|---|
| Directional mediator tests are not causal validation (A) | Event-study / lagged-regression edge tests with HAC errors, placebos, permutation, robustness, walk-forward stability, Holm control, path mediation, competing explanations, registered classification |
| Point-in-time estimation | `complete_at` per observation; tests that perturb all post-cutoff data and require identical estimates |
| Supporting vs contradicting document evidence with coverage (B) | `retrieval/documents.py` |
| Hypothesis sign consistency (C) | New check: 91% of the real model's checkable hypotheses are sign-inconsistent; the pipeline abstains on them |
| Single verified data path (D) | Bootstrap = pin check + hash check + library build; Bloomberg import = hash + panel reproduction + ALFRED release-date check |

## Previous results (from ProtoFin docs, not re-run)

- First real-model run (qwen3:4b, Kaggle) failed G3a and G3b. Protocol 1.1 fixed the pipeline defects that run exposed (final-answer turn, assistant-turn replay, whole-word node search, rival check, exit codes).
- Rerun under protocol 1.1 still failed: G3b accuracy 0.567 (≥ 0.80 needed) with 2 opposite-direction errors, and G3a schema-valid rate 0.977 (≥ 0.98 needed).
- The development backtest is labelled EXPLORATORY because these gates failed. Phase 1 does not use it.
