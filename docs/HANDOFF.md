# Handoff guide

For a team picking this work up. Read the [root README](../README.md) first for the overview, and [ARCHITECTURE.md](ARCHITECTURE.md) for how the pieces relate.

## Where to start

1. **To understand the current direction**, start with the ProtoFin desk alert: [`projects/protofin/docs/ALERT_SYSTEM.md`](../projects/protofin/docs/ALERT_SYSTEM.md), then `projects/protofin/harness/`. It is the most recent work (2026-11-19 to 2026-12-04). It runs on free public data, and its unit tests and dry runs pass.
2. **To understand the earlier allocation work**, read [`projects/protofin/README.md`](../projects/protofin/README.md) (LLM committee plus Black-Litterman), then the unified comparison in [`experiments/protofin-comparison/unified_comparison/README.md`](../experiments/protofin-comparison/unified_comparison/README.md).
3. **To understand the Causal RAG line**, read in order: [`experiments/causal-rag-mvp`](../experiments/causal-rag-mvp/) (one-event feasibility), [`projects/causetrace`](../projects/causetrace/) (the knowledge graph), then [`projects/causal-rag`](../projects/causal-rag/) (Phase 1 validation, including `docs/LIMITATIONS.md`).

## Reproduce what can be reproduced today

Each component keeps its own dependencies. Make one virtual environment per component and run commands **from the component's folder**: where its README says "repository root", read "component folder". The commands below ran successfully on 2026-12-16 (see [VERIFICATION.md](VERIFICATION.md)). None of them needs a paid API.

```bash
# ProtoFin (desk alert, harness): Python 3.12
cd projects/protofin
pip install "numpy>=1.26" "pandas>=2.1" "xlrd>=2.0.1"
python -m unittest discover -s tests            # 85 tests
python -m harness.desk --dry-run                # live public data, writes nothing
(cd desk-ui && npm ci && npm run build)         # rebuilds site/desk; should match the committed copy

# causal-rag unit tests: Python 3.12, uv
cd projects/causal-rag && uv sync --frozen && uv run pytest -q -rs   # 28 passed, 10 integration tests skipped

# CauseTrace unit tests (no data needed)
cd projects/causetrace
pip install pandas pyarrow networkx fastapi httpx pydantic pytest torch==2.8.0 faiss-cpu==1.13.0   # the set verified; full app: requirements.txt
python -m pytest -q tests                       # 53 tests

# causal-rag-mvp: exact offline reproduction from cached LLM responses
cd experiments/causal-rag-mvp && pip install -r requirements.txt
export PYTHONPATH=src CRAG_MAX_LLM_CALLS=0      # any cache miss stops instead of calling a model
for s in retrieve assess evaluate report; do python -m crag.cli $s; done
git status --porcelain .                        # empty = outputs reproduced exactly

# Unified SPY/TLT comparison (development months only)
cd experiments/protofin-comparison
pip install numpy pandas scikit-learn scipy pytest networkx requests jsonschema
python stage2/scoring/fetch_pinned_inputs.py --manifest stage2/reproducibility/stage2_data_snapshot_manifest_v3_2026-10-27.json
python stage2/scoring/fetch_pinned_inputs.py --manifest native_backtest/config/native_data_manifest_v1.json
python -m unified_comparison.run --grid --mapping both   # reproduces unified_comparison/out to about 1e-15
python -m http.server 8000 --directory site              # then open /unified.html

# Demos: saved results, no backend
python -m http.server 8000 --directory demos/causal-rag-demo
```

The first pinned-input fetch reports one failure (`risk_free_component_pinned`, see below). The grid still reproduced the committed outputs.

## What is incomplete

| Area | State | Evidence |
|---|---|---|
| Desk alert | Working prototype. Alert thresholds are **placeholders chosen by the team**; the desk is meant to set them. Live calls scored so far: 0 of 2. Direction of yield moves is explicitly **not** forecast. | `projects/protofin/config/desk.json` (`desk_owned_settings`), `docs/ALERT_SYSTEM.md`, dry-run output |
| Causal RAG reliability | **No passing real-model evaluation.** The qwen3:4b run fails gates G3a and G3b. Protocol 1.2 is preregistered but has not been rerun. | `projects/causal-rag/README.md` Status, `docs/LIMITATIONS.md`, `sources/protofin/ap3-qwen3-runs` |
| Causal RAG documents | BLS returns HTTP 403, so the run uses a reduced-evidence configuration. | `projects/causal-rag/README.md` |
| Causal RAG in the allocation comparison | **Pending.** The SPY/TLT agent fork `native_backtest/ap3_spytlt/` has never been run with a model. | `experiments/protofin-comparison/unified_comparison/README.md` |
| Unified comparison | Development window 2019-03…2022-12 only. The protected test window is sealed and has not been run. | same |
| causal-rag-mvp and demo | One event, model-provisional labels, no human review yet (annotation sheets have blank human columns). | `experiments/causal-rag-mvp/README.md` Limitations |
| Benchmarks (FinCausal, AVeriTeC) | Small development runs only (n=12 each); full-split runs not executed. | `demos/causal-rag-demo/README.md` |
| Deterministic MVP tests | 9 of 16 fail on upstream `main` because the tests still need `deterministic_data1.xlsx`, which was deleted upstream. | VERIFICATION.md section 4 |
| Comparison test suite | 5 failures, pre-existing: missing `RELEASE_MANIFEST.sha256`, mediator inputs not fetched, and two bit-exact float assertions. | VERIFICATION.md section 4 |
| Unmerged ProtoFin branches | `backtest`, `level-playing-field`, `decision-support`, `approach-2`, `deterministic-model` and others hold work not in `main`. | [REPOSITORY_SOURCES.md](REPOSITORY_SOURCES.md) |

## Restricted and external data

None of the following is in this repository's current files. Obtain each through the channel listed.

| Data | Needed by | How to obtain | Notes |
|---|---|---|---|
| **Bloomberg economic-release workbook**: `deterministic_data2 - Oct26.xlsx`, its policy-extended copy `deterministic_data2_policy_extended_COPY.xlsx` (SHA-256 `646659…77e57d1`), and the older `deterministic_data1.xlsx` | `projects/protofin/deterministic-model/` (`--workbook`), `projects/causal-rag` (`CAUSAL_RAG_BLOOMBERG_XLSX`), rebuilding `stage2/data` panels | Team Duke SharePoint (team access only, per `projects/causal-rag/configs/upstreams_v1.json`); requires Bloomberg Terminal entitlement to refresh | Bloomberg-licensed. The two `.xlsx` files are git-ignored at their old paths. **Older commits in this repository's history still contain them**: treat the repository as restricted, and decide with BNY whether history needs purging before any wider sharing. |
| Bloomberg-derived surprise data (Stage 2 panels, deterministic MVP outputs, saved AP3 run records) and the release-level survey table `clean_releases.csv` | Unified comparison, Stage 2, deterministic MVP | Derived data is committed. `clean_releases.csv` was removed from the current files; regenerate it with `deterministic_mvp.py` and the workbook. | **Licensing decision needed** before any public release (see VERIFICATION.md section 8 and the README's "Public release status"). |
| Garg & Fetzer *Causal Claims in Economics* | CauseTrace runtime files, AP3 agents, causal-rag | [prashgarg/CausalClaimsInEconomics](https://github.com/prashgarg/CausalClaimsInEconomics); build with `projects/causetrace/notebooks/build_index.ipynb` | No published licence, so do not redistribute. The CauseTrace index is about 1.7 GB, and embedding takes hours on a laptop. |
| Pinned market and macro inputs (SPY, TLT, IEF, LQD, VIX, curve, credit, cash) | Stage 2, native backtests, unified comparison, causal-rag bootstrap | `stage2/scoring/fetch_pinned_inputs.py` with the manifests in `stage2/reproducibility/` and `native_backtest/config/`; each file is a third-party GitHub copy, hash-verified | **`serorjb/fx_case` (risk-free component) no longer exists.** That input cannot be restored as pinned. The committed `stage2/data/risk_free/DTB4WK_combined…csv` already contains the combined series. `causal-rag bootstrap` will fail on this file until the manifest is amended (a new configuration version). |
| FinCausal 2026 and AVeriTeC dev | `demos/causal-rag-demo/pipeline` benchmarks | `python -m crag.cli bench-download` | CC BY-NC(-SA). Not committed. |
| FOMC-RoBERTa model (about 500 MB, default `tim9510019/FOMC-RoBERTa`) | `projects/protofin/news_pipeline.py --backfill` | Hugging Face (downloaded automatically) | The default is an ungated re-train; the original `gtfintechlab` model is gated. The committed `data/news/fomc_index.csv` means the desk alert does not need it. |
| BGE-M3 embedding model | CauseTrace | Hugging Face via FlagEmbedding | — |

## Credentials and services

| Variable or service | Used by | Required? |
|---|---|---|
| `OPENAI_API_KEY` | ProtoFin committee (`server.py`, `scripts/build_signals.py --reference`), desk brief when `DESK_LLM=1`, the Cloudflare Pages Function | Only for live committee runs; **paid**. Template: `projects/protofin/.env.example` |
| `claude` CLI login, or `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` with `CRAG_LLM_PROVIDER` | causal-rag-mvp and demo pipeline assessor | Only for uncached calls; **paid**. Cached runs need nothing. |
| Ollama with `qwen3:4b` (`AP3_OLLAMA_URLS`, `CAUSETRACE_OLLAMA_URL`) | CauseTrace explanations, AP3 agents, causal-rag reliability reruns | Free and local |
| `HF_TOKEN`, `AP3_HF_ENDPOINT_URL`, `DEEPINFRA_API_KEY`, AWS Bedrock (`AWS_REGION`) | Alternative AP3 inference providers | Optional; **paid**, guarded by `AP3_ALLOW_PAID_INFERENCE` |
| `CRAG_SEC_CONTACT`, BLS contact (`--bls-contact`) | Polite User-Agent for SEC EDGAR and BLS | Needed to fetch those sources |
| Cloudflare (`wrangler login`, or `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`) | Publishing protofin.pages.dev | Only to deploy; the account belongs to the ProtoFin owner |

No credentials are stored in this repository. Never commit a `.env` file; the root `.gitignore` excludes `.env` everywhere.

## Automation that is switched off here

The ProtoFin weekday job (refresh signals, commit as protofin-bot, optionally publish to Cloudflare) and every component's CI live under component folders, where GitHub does not run them. GitHub Actions is also **disabled** for this repository. To turn CI back on deliberately, copy the workflow you want to a root `.github/workflows/` file, add `working-directory:` for its component, re-enable Actions in the repository settings, and do **not** restore the scheduled commit or deploy steps unless you mean this repository to publish.

## Keeping in sync with the originals

The original repositories remain the place where their owners work. To pull later commits into a folder, keeping history:

```bash
git subtree pull --prefix=projects/protofin https://github.com/androidilicious/protofin.git main
```

Do not add `--squash`. Record the new commit in [REPOSITORY_SOURCES.md](REPOSITORY_SOURCES.md).
