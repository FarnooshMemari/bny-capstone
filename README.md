# Duke × BNY capstone: consolidated repository

This repository consolidates seven source repositories developed across our Duke × BNY capstone project. It brings together earlier portfolio allocation work, causal knowledge graphs, Causal RAG experiments, and demonstrations for review and knowledge transfer. Original commit histories and author attribution are preserved. The components retain their individual setup requirements.

The ProtoFin folder also contains the team's most recent work, a desk alert for the size of the next 10-year Treasury yield move (see [The project in brief](#the-project-in-brief)). The components were developed separately: **each still runs on its own, with its own dependencies, and they have not been merged into one pipeline.** Which components call each other and which are only copies is set out in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

> **Visibility: private.** This repository is not ready for public release: restricted Bloomberg data remains in its preserved history. See [Public release status](#public-release-status).

## Source repositories

| Folder in this repository | Original repository | Imported branch @ commit |
|---|---|---|
| [`projects/protofin/`](projects/protofin/) | [androidilicious/protofin](https://github.com/androidilicious/protofin) | `main` @ `e7cd79d` |
| [`projects/causetrace/`](projects/causetrace/) | [claireoh-duke/CauseTrace](https://github.com/claireoh-duke/CauseTrace) | `main` @ `82abe0a` |
| [`projects/causal-rag/`](projects/causal-rag/) | [FarnooshMemari/causal-rag](https://github.com/FarnooshMemari/causal-rag) | `main` @ `9e0bef2` |
| [`experiments/causal-rag-mvp/`](experiments/causal-rag-mvp/) | [FarnooshMemari/causal-rag-mvp](https://github.com/FarnooshMemari/causal-rag-mvp) | `main` @ `389f826` |
| [`experiments/protofin-comparison/`](experiments/protofin-comparison/) | [FarnooshMemari/Temp](https://github.com/FarnooshMemari/Temp) | `feature/unified-spytlt-comparison` @ `85a83a1` |
| [`demos/causal-rag-demo/`](demos/causal-rag-demo/) | [FarnooshMemari/causal-rag-demo](https://github.com/FarnooshMemari/causal-rag-demo) | `research-benchmarks` @ `8293912` |
| [`demos/causal-rag-demo-preview/`](demos/causal-rag-demo-preview/) | [FarnooshMemari/causal-rag-demo-preview](https://github.com/FarnooshMemari/causal-rag-demo-preview) | `main` @ `98a3068` |

The other branches of these repositories are kept as `sources/<repo>/<branch>`. Full SHAs and the reasons for each branch choice are in [docs/REPOSITORY_SOURCES.md](docs/REPOSITORY_SOURCES.md).

## Team and contributors

The people below wrote the commits in the source repositories, identified from commit metadata and the GitHub accounts GitHub links those commits to. Their commits keep their original authorship in this repository's history.

| Person | GitHub | Where their commits are |
|---|---|---|
| Diwas Puri | [@androidilicious](https://github.com/androidilicious) | ProtoFin: `main` and most ProtoFin branches (commits appear under both "androidilicious" and "Diwas Puri") |
| yangqy03 | [@yangqy03](https://github.com/yangqy03) | ProtoFin: the deterministic model on `main` (pull requests #2 and #3) and the `deterministic-model` branch |
| Ammy Lin | [@ammylin](https://github.com/ammylin) | ProtoFin branches `deterministic-model` and `fix/deterministic-backtest`, kept here as `sources/protofin/deterministic-model` and `sources/protofin/fix/deterministic-backtest`. Not on ProtoFin `main`. |
| claireoh-duke | [@claireoh-duke](https://github.com/claireoh-duke) | CauseTrace (`projects/causetrace/`) |
| Farnoosh Memari | [@FarnooshMemari](https://github.com/FarnooshMemari) | causal-rag, causal-rag-mvp, Temp (`experiments/protofin-comparison/`), both demos, and several ProtoFin branches. Maintains this consolidated repository. |

Names are shown as they appear on GitHub profiles or in commit metadata; where a profile gives no name, the username is shown. androidilicious, claireoh-duke, yangqy03 and Ammy Lin are team members invited to collaborate on this repository with Write access (invitations sent 2026-12-16).

Some ProtoFin commits come from automation rather than people: `protofin-bot` (daily signal refresh), "Protofin AP3 free runner" (saved model runs), and "Claude" (an AI coding agent the ProtoFin team used). They are kept as recorded and are not team members.

## The project in brief

The team explored how public macroeconomic information, language models and causal knowledge graphs could support decisions at an investment office. The work went through two directions.

**Earlier direction: portfolio allocation (September–early November 2026).** The question was whether macro signals and LLM judgement could improve a stock/bond allocation. Repository evidence:

- **ProtoFin** (from 2026-09-22): an "AI investment committee" of LLM personas whose views feed a Black-Litterman optimizer for a SPY/TLT split.
- A **deterministic model** of macro-release surprises built from Bloomberg data (first commit 2026-10-03; merged into ProtoFin through pull requests on 2026-10-06 and 2026-11-02).
- **Approach comparisons** on shared evaluators: ProtoFin's `backtest` and `level-playing-field` branches, and the unified SPY/TLT comparison from the Temp repository (2026-10-27 to 2026-10-30).
- A **Causal RAG** line to test whether graph-guided evidence retrieval could supply "approach 3": causal-rag-mvp (2026-10-06), the demo (2026-10-15), CauseTrace (2026-10-18), and Causal RAG Phase 1 (2026-11-04). Phase 1 deliberately dropped allocation and only tested whether proposed macro-financial pathways hold up historically.

**Newer direction: an alert for the bond desk (mid-November to December 2026).** Following the team's meeting with the CIO Office, the most recent work on ProtoFin `main` moves from "what allocation?" to "how large could the next move in the 10-year Treasury yield be?". A **signal harness** (merged 2026-11-19) collects dated public signals. A **desk alert** (2026-12-04) forecasts the *size*, not the direction, of the next 10-year yield move each weekday, compares it with an alert line, and writes a brief in which every number is checked and chained by hash. The repositories do not record the meeting itself; the evidence for the shift is this change in what was built (see [`projects/protofin/docs/ALERT_SYSTEM.md`](projects/protofin/docs/ALERT_SYSTEM.md)).

None of this work claims causal identification, forecasting accuracy beyond what each component's own documents report, or any financial improvement. Validation status is given per component below.

## Repository map

| Folder | What it is | Status | Relationship |
|---|---|---|---|
| [`projects/protofin/`](projects/protofin/) | ProtoFin: LLM committee allocator, deterministic model, **signal harness and desk alert** | Desk alert: working prototype; tests and live dry runs pass. Committee: needs an OpenAI key. Deterministic model: needs the restricted Bloomberg workbook. | Main project. Its unmerged branches (`backtest` and others) are kept under `sources/protofin/…` |
| [`projects/causetrace/`](projects/causetrace/) | CauseTrace: explorable knowledge graph of research cause→effect claims, with a local LLM explainer | Tests and frontend build pass. The app needs a dataset and index you build yourself (~1.7 GB). | Graph used, via a vendored copy, by ProtoFin's Causal RAG agents and by `causal-rag` |
| [`projects/causal-rag/`](projects/causal-rag/) | Causal RAG Phase 1: hypothesis → graph path → documents → empirical tests | Unit tests pass. No passing real-model reliability run. Bootstrap currently blocked by a deleted upstream data repository. | Imports ProtoFin `backtest` @ `5d845e2` (pinned) and CauseTrace @ `82abe0a` |
| [`experiments/causal-rag-mvp/`](experiments/causal-rag-mvp/) | One-event feasibility study: graph-guided versus ordinary retrieval | Complete and frozen. Reproduces exactly from cached LLM responses. | Ancestor of the demo pipeline |
| [`experiments/protofin-comparison/`](experiments/protofin-comparison/) | Unified one-month SPY/TLT comparison (Static, Deterministic, Jev, Committee; Causal RAG pending), on a copy of ProtoFin's `backtest` line | Development-window results reproduce from pinned inputs. Causal RAG slot pending. 5 known test failures that predate consolidation. | Copy of ProtoFin `backtest` (made without history) plus new comparison code. Imported from the Temp repository. |
| [`demos/causal-rag-demo/`](demos/causal-rag-demo/) | Static research viewer (saved results) and offline benchmark pipeline | Viewer works. Pipeline tests pass. Benchmark runs are small samples. | Pipeline extends `causal-rag-mvp` |
| [`demos/causal-rag-demo-preview/`](demos/causal-rag-demo-preview/) | Published static copy of the viewer above | Static only | Copy of `demos/causal-rag-demo` |
| [`docs/`](docs/) | Handoff documentation | | |

How the components connect, including which links exist in code and which are only copies or proposals: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Suggested reading order for Tianji

1. This README, then [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (10 minutes).
2. **Newer direction:** [`projects/protofin/docs/ALERT_SYSTEM.md`](projects/protofin/docs/ALERT_SYSTEM.md). Then open the desk page locally (`python -m http.server 8000 --directory projects/protofin/site`, then visit `/desk/`).
3. **Earlier direction:** [`projects/protofin/README.md`](projects/protofin/README.md) (committee + Black-Litterman), then [`experiments/protofin-comparison/README.md`](experiments/protofin-comparison/README.md) for the approach comparison and why Causal RAG was left pending.
4. **Causal RAG line:** [`experiments/causal-rag-mvp/README.md`](experiments/causal-rag-mvp/README.md) → [`projects/causetrace/README.md`](projects/causetrace/README.md) → [`projects/causal-rag/README.md`](projects/causal-rag/README.md) and its [`docs/LIMITATIONS.md`](projects/causal-rag/docs/LIMITATIONS.md).
5. [docs/HANDOFF.md](docs/HANDOFF.md) for reproduction steps, data and open items; [docs/VERIFICATION.md](docs/VERIFICATION.md) for exactly what was checked.

## Setup and running

Each component has its own README with a new section at the top giving its purpose, status, inputs and outputs, and **commands marked as verified or not tested**. Work inside the component's folder, with a separate virtual environment for each component.

| Component | Quick check that runs without credentials or restricted data | Details |
|---|---|---|
| ProtoFin harness and desk | `cd projects/protofin && pip install "numpy>=1.26" "pandas>=2.1" "xlrd>=2.0.1" && python -m unittest discover -s tests && python -m harness.desk --dry-run` | [README](projects/protofin/README.md) |
| CauseTrace | `cd projects/causetrace && python -m pytest -q tests` (needs torch and faiss-cpu) | [README](projects/causetrace/README.md) |
| causal-rag | `cd projects/causal-rag && uv sync --frozen && uv run pytest -q -rs` | [README](projects/causal-rag/README.md) |
| causal-rag-mvp | `cd experiments/causal-rag-mvp && PYTHONPATH=src CRAG_MAX_LLM_CALLS=0 python -m crag.cli report` | [README](experiments/causal-rag-mvp/README.md) |
| Unified comparison | fetch pinned inputs, then `python -m unified_comparison.run --grid --mapping both` | [README](experiments/protofin-comparison/README.md) |
| Demos | `python -m http.server 8000 --directory demos/causal-rag-demo` | [README](demos/causal-rag-demo/README.md) |

Full commands and results: [docs/HANDOFF.md](docs/HANDOFF.md#reproduce-what-can-be-reproduced-today) and [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Saved outputs versus live execution

| You can view from committed files (no keys, no backend) | Needs live execution |
|---|---|
| Causal RAG demo and preview sites (`demos/`) | ProtoFin committee runs (OpenAI API, paid) |
| ProtoFin static site and desk page from `projects/protofin/site/` (saved signals, saved committee runs, desk records) | A new desk record (`python -m harness.desk`, free public data) |
| Unified comparison dashboard `experiments/protofin-comparison/site/unified.html` | CauseTrace app (local dataset and index, Ollama) |
| causal-rag-mvp outputs and `outputs/comparison.md` | causal-rag `bootstrap` / `validate` / `run` / `reliability` (pinned upstream data, Bloomberg workbook, Ollama) |
| causal-rag validation, reliability and demo summaries (`projects/causal-rag/outputs/`, `docs/DEMO_REPORT.md`) | Deterministic model (Bloomberg workbook) |
| CauseTrace evaluation reports (`projects/causetrace/evaluation/`) | Demo pipeline benchmark runs (dataset downloads, LLM calls) |

## External data, credentials, models and services

Nothing restricted is in the current files, and no credentials are stored. You will need, depending on the component:

- **Bloomberg economic-release workbook** (restricted; team SharePoint): ProtoFin deterministic model and causal-rag. Panels derived from it are committed in `experiments/protofin-comparison/stage2/data/`.
- **Garg & Fetzer *Causal Claims in Economics* data** (no published licence; build locally): CauseTrace and the Causal RAG agents.
- **Pinned third-party price and macro files** (fetched and hash-checked by scripts): Stage 2, the comparison, causal-rag. One source repository has disappeared.
- **API keys, all optional and paid:** `OPENAI_API_KEY` (ProtoFin committee), the `claude` CLI or an Anthropic/OpenAI key (uncached causal-rag-mvp calls).
- **Free local services:** Ollama with `qwen3:4b`, Hugging Face models (FOMC-RoBERTa, BGE-M3).

Full list with how to obtain each: [docs/HANDOFF.md](docs/HANDOFF.md#restricted-and-external-data).

## Limitations, incomplete work and next steps

- **No component is validated for use in decisions.** The desk alert is a prototype with placeholder thresholds and no scored live forecasts yet. Causal RAG has no passing real-model reliability run. Comparison results cover a 46-month development window only.
- **Duplicated code.** `experiments/protofin-comparison` duplicates ProtoFin's `backtest` line, and the demo pipeline duplicates causal-rag-mvp. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) says which copy to use for what.
- **Unmerged ProtoFin branches** hold substantial work that is not in `projects/protofin/`; they are preserved under `sources/protofin/…`.
- **Known breakages that predate consolidation:** deterministic-model tests need a workbook deleted upstream; 5 comparison tests fail; a pinned data repository (`serorjb/fx_case`) has disappeared, which blocks `causal-rag bootstrap`.
- **Data governance:** restricted Bloomberg data remains in this repository's history, so it stays private. See [Public release status](#public-release-status).

Suggested next steps, each drawn from the open items above (none has been started):

1. Have the desk set the alert thresholds in `projects/protofin/config/desk.json`, and score the live forecasts as they mature.
2. Decide the Bloomberg data question (history purge; derived panels).
3. Replace the missing pinned risk-free input with a new configuration version so `causal-rag bootstrap` works again.
4. If Causal RAG stays in scope: rerun protocol 1.2 with a free local model, then decide whether the SPY/TLT agent fork should be run.
5. Choose between `level_playing_field` and `unified_comparison`, and merge or retire the remaining ProtoFin branches.

## Sources and preserved history

The seven source repositories and their folders are listed in [Source repositories](#source-repositories).

Every folder was imported with `git subtree` **without squashing**, so each original commit appears in this repository's history with its original hash, author, date and message (for example, `git log sources/causetrace/main` shows claireoh-duke's commits). A path-filtered `git log -- projects/causetrace` shows only the import and later commits, because the original commits recorded their files at their own repository's root. Use the `sources/…` branches, the import commit's second parent, or `git log --follow` on a file's original path to see who wrote what. Every branch of every source repository is also kept as `sources/<repo>/<branch>`. Full SHAs, branch relationships and the provenance of the Temp copy: [docs/REPOSITORY_SOURCES.md](docs/REPOSITORY_SOURCES.md).

Only Git history was carried over. **Issues, pull requests and their discussions, Actions history, secrets, and Pages or Cloudflare settings stayed in the original repositories**, which are unchanged and remain the place where their owners work. GitHub Actions is disabled here, and nothing in this repository deploys.

## Public release status

**This repository is private and should stay private until the decision below is made.** Assessed on 2026-12-16; details in [docs/VERIFICATION.md](docs/VERIFICATION.md#8-public-release-assessment-2026-12-16).

- **Raw Bloomberg data in history.** Two Bloomberg Terminal workbooks (`deterministic_data1.xlsx`, `deterministic_data2 - Oct26.xlsx`) and a release-level Bloomberg survey table (`clean_releases.csv`: actual values plus survey median, average, high, low and standard deviation per Bloomberg ticker) have been removed from the current files but remain in preserved commits.
- **Bloomberg-derived data in the current files.** Monthly surprise z-scores computed from those workbooks: `experiments/protofin-comparison/stage2/data/model_*panel*.csv` and `stage1_macro_panel_snapshot.csv`, `deterministic-model/deterministic_mvp/outputs/*surprise*`, `model_dataset.csv` and `monthly_features.csv` (in both `projects/protofin/` and `experiments/protofin-comparison/`), plus per-month surprise values inside the saved model runs in `native_backtest/out/ap3/`. These are not raw Bloomberg fields, but they are calculated from them.
- **Removing the raw data requires rewriting history.** That would give new hashes to 90 of the 305 commits, including ProtoFin `main` back to 2026-10-03 and the imported Temp branch, which breaks the guarantee that original commit hashes are preserved. Removing the derived data as well would rewrite more.

Making this repository public requires one of the following decisions from the repository owner:

1. **Confirmed permission** (under the BNY or Duke Bloomberg licence) to redistribute both the raw workbook content and the derived surprise data publicly. The repository could then be made public as it is. Or:
2. **Approval to rewrite history**, so that a separate public copy can be published without the restricted files. In that copy, the affected commits would have new hashes and the original hashes would remain only in this private repository. Without redistribution permission for the derived data, those files would also have to be removed or replaced.

The original public repositories androidilicious/protofin and FarnooshMemari/Temp already contain the same files. That is outside the scope of this repository and has not been changed.
