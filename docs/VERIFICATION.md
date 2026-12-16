# Verification record

What was checked while building this repository on 2026-12-16, with the outcome of each check. **"Passed" is used only for checks that were run and passed.** Checks that were not run are listed as such, with the reason.

Environment: macOS (Apple silicon), git 2.39.5, uv 0.13.7 with CPython 3.11.18 and 3.12.11, Node.js 26.7.0. Each component got its own virtual environment. Tests ran in a **fresh `git clone` of this repository**, not in the working copy. Section 7 records the final check from a fresh clone of the pushed GitHub repository.

No paid API was called and no LLM was queried. The only network use was dependency installs, the small pinned price files in section 5, and the read-only live-source dry runs in section 4.

## 1. History and authorship

| Check | Result |
|---|---|
| Each of the 7 imported source commits is an ancestor of `main` | **Passed** (7/7) |
| Each imported folder's tree equals its source commit's tree (git tree hash) | **Passed** (7/7): file contents are byte-identical at import |
| Full commit log of each source (hash, author name, author email, author date, subject for every commit) equals the log in this repository | **Passed** (7/7, compared by SHA-1 fingerprint of the log) |
| Imports without `--squash` | **Passed**: every import is a merge commit with the original commit as second parent |
| All 27 source branches preserved at their original SHAs under `sources/…` | **Passed** (see [REPOSITORY_SOURCES.md](REPOSITORY_SOURCES.md)) |
| Original authors present: protofin-bot, androidilicious / Diwas Puri, Ammy Lin, yangqy03, Farnoosh Memari, claireoh-duke, Claude (commits authored by AI agents in ProtoFin), Protofin AP3 free runner | **Passed**: unchanged. Nothing was re-attributed. |
| Original repositories unchanged | **Passed**: only read (`git clone --mirror`, `gh repo view`, `gh api …/pages` GET). No push, setting change, archive or deletion. |

## 2. Secrets and restricted data

| Check | Result |
|---|---|
| Regex scan of **every blob in every ref** of all 7 sources for OpenAI, Anthropic, GitHub, AWS, Google, Hugging Face, Slack and Cloudflare tokens, private keys, and generic `key/secret/token/password = "…"` assignments | **No credentials found.** 27 hits were reviewed without printing values, and all are false positives: URL slugs and words containing `…risk-…`, a constant named `OPENING_TOKEN`, and one public front-end `xApikey` embedded in a saved third-party web page (`experiments/causal-rag-mvp/data/raw/consensus/cnbc.html`, page source captured from cnbc.com; not a team credential). |
| `.env`, `*.pem`, `id_rsa`, `credentials.json`, `*.key`, `*.p12` anywhere in history | **None found.** Only `.env.example` templates, which contain no values. |
| Bloomberg Terminal data | **Found in history, removed from the current tree.** `deterministic_data1.xlsx` and `deterministic_data2 - Oct26.xlsx` contain Bloomberg `BDH` pulls and `BN_SURVEY_MEDIAN` consensus fields. They were deleted from the working tree in commit "Remove Bloomberg-derived workbooks from the current tree" and git-ignored. **They remain in imported history** (ProtoFin commits from `2d15797`, Temp `06ca2e1`, and preserved branches), as they do in the public source repositories. History was **not** rewritten. See [HANDOFF.md](HANDOFF.md#restricted-and-external-data). |
| Bloomberg-derived tables still in the tree | `experiments/protofin-comparison/stage2/data/model_*_panel*.csv` and `stage1_macro_panel_snapshot.csv` hold surprise z-scores computed from the Bloomberg workbook. They are **left in place**: the ProtoFin team's own data policy commits them, and the comparison needs them. `projects/causal-rag` follows a stricter rule and never commits derived tables. **This inconsistency needs a licensing decision by the team.** |
| `BNY_Macro_Signal_Inventory.xlsx` | Inspected: a team-written signal shortlist (research notes). Not Bloomberg data. Kept. |

## 3. GitHub Actions and deployment

| Item | Status in this repository |
|---|---|
| `projects/protofin/.github/workflows/build-signals.yml`: weekday cron, commits as protofin-bot, optional Cloudflare deploy | **Inert**: GitHub runs workflows only from the repository root's `.github/workflows/`. No root workflow was added. |
| `projects/protofin/.github/workflows/harness-check.yml`, `projects/causal-rag/.github/workflows/ci.yml`, `experiments/protofin-comparison/.github/workflows/{build-signals,validate-unified}.yml` | **Inert** (same reason) |
| Preserved `sources/…` branches, which keep their workflows at the root | **Actions disabled at the repository level** before the first push (`PUT /repos/{owner}/bny-capstone/actions/permissions enabled=false`). Otherwise causal-rag's `on: [push]` CI would run on push. Schedules run only on the default branch, which has no root workflows. |
| `wrangler.toml`, `deploy.cmd`, `functions/` (Cloudflare Pages) | Unchanged. **Nothing was deployed.** They deploy only when someone with Cloudflare access runs them. |
| GitHub Pages | Not enabled for this repository. |

## 4. Tests and smoke checks by component

### projects/protofin (ProtoFin `main` @ `e7cd79d`)

| Check | Command (from `projects/protofin/`) | Result |
|---|---|---|
| Harness, desk and agent unit tests (CI dependency set: numpy, pandas, xlrd; Python 3.12) | `python -m unittest discover -s tests` | **Passed**: 85 tests |
| Desk UI rebuild matches the committed page | `cd desk-ui && npm ci && npm run build`, then `git diff -- ../site/desk` | **Passed**: no difference |
| Desk record chain | `node desk-ui/scripts/verify-chain.mjs` | **Passed**: "chain ok: 15 record(s)" |
| Harness dry run against live public sources (writes nothing) | `python -m harness.run --dry-run --strict` | **Passed** on 2026-12-16: 4 of 4 signals |
| Desk alert dry run (writes nothing; `DESK_LLM=0`, no OpenAI key) | `python -m harness.desk --dry-run` | **Passed**: template brief, chain ok |
| Deterministic MVP tests | `cd deterministic-model/deterministic_mvp && python -m pytest tests` | **Fails without the Bloomberg workbook** (16 errors, expected). With `deterministic_data2 - Oct26.xlsx` restored locally: **7 passed, 9 errors**, because the tests also need `deterministic_data1.xlsx`, which upstream `main` deleted on 2026-11-04 (`52880b3`). **This failure is pre-existing upstream.** With both workbooks restored from history (local only, not committed): **16 passed**. |
| Committee server `python server.py`, `news_pipeline.py --backfill`, `scripts/build_signals.py --reference` | — | **Not run**: they call the OpenAI API (paid) and download about 500 MB of model weights. |

### projects/causetrace (CauseTrace @ `82abe0a`)

| Check | Result |
|---|---|
| `python -m pytest tests` (synthetic fixtures; pinned `torch==2.8.0`, `faiss-cpu==1.13.0`; Python 3.12, while the README documents 3.9) | **Passed**: 53 tests. Without torch and faiss only `test_stage2` and `test_suggest` import (23 passed). |
| `cd frontend && npm ci && npm run build` | **Passed** (Vite chunk-size warning only) |
| Live app `./run_causetrace.sh start` | **Not run**: needs `data/macro_claims.parquet` and a 1.7 GB FAISS index built from Garg & Fetzer data (not redistributable), the BGE-M3 model and Ollama `qwen3:4b`. |

### projects/causal-rag (@ `9e0bef2`)

| Check | Result |
|---|---|
| `uv sync --frozen` | **Passed** |
| `uv run pytest -q -rs` | **Passed: 28 passed, 10 skipped.** The skipped tests are integration tests that need `causal-rag bootstrap` and the Bloomberg import. Their test markers say they are skipped, not passed. |
| `uv run python scripts/make_demo_report.py` | **Passed**: `docs/DEMO_REPORT.md` regenerated byte-identical from `outputs/demo/` |
| `uv run causal-rag --help` | **Passed** |
| `uv run causal-rag bootstrap` | **Not run, expected to fail.** It downloads ProtoFin and the Garg & Fetzer claim shards, and its Stage 2 manifest includes `risk_free_component_pinned` from `github.com/serorjb/fx_case`, which **no longer exists** (HTTP 404 on 2026-12-16; confirmed in section 5). Every later command depends on bootstrap. |
| `corpus fetch`, `validate`, `run`, `reliability`, `demo` | **Not run**: they depend on bootstrap, the restricted workbook, or a local Ollama model run. |

### experiments/causal-rag-mvp (@ `389f826`)

| Check | Result |
|---|---|
| `PYTHONPATH=src python -m pytest -q tests` | **Passed**: 17 tests (the README says 9; `tests/test_v2_e1.py` was added later) |
| Offline reproduction: `retrieve`, `assess`, `evaluate`, `report` with `CRAG_MAX_LLM_CALLS=0` | **Passed**: 0 uncached LLM calls, $0, and every committed output reproduced **byte-identical** |
| `verify-refs`, `fetch` (and so `all`) | **Not run**: they re-query Crossref and re-download sources from the web. |

### experiments/protofin-comparison (Temp @ `85a83a1`)

| Check | Result |
|---|---|
| The repository's own CI set: `pytest unified_comparison/test_level_playing_field.py unified_comparison/test_unified.py native_backtest/tests/test_ap3_spytlt_hardening.py`, plus dashboard files present | **Passed**: 19 tests |
| `pytest mvp/tests/test_dashboard_data.py` | **Passed**: 49 tests |
| `pytest stage2` | **Passed**: 24 passed, 1 skipped |
| `pytest native_backtest/tests` (full suite, with pinned inputs fetched) | **5 failed, 164 passed, 12 skipped.** Failures: (a) 2 tests need `RELEASE_MANIFEST.sha256`, which exists on ProtoFin `backtest` but was never copied into Temp; (b) 1 test needs mediator inputs from `ap3_mediator_manifest_v*.json`, which were not fetched; (c) 2 tests require bit-exact equality (`== 0.0`) and differ by 4e-17 in this environment. **Identical result in a checkout of the original Temp branch at its own root**, so these are not caused by the move. Before the pinned inputs were fetched: 7 failed, 17 errors. |
| Pinned input fetch, Stage 2 manifest v3 + `native_data_manifest_v1` | 12 of 13 files fetched and SHA-256 verified. **`risk_free_component_pinned` failed: `serorjb/fx_case` is gone.** |
| Rerun of the development grid `python -m unified_comparison.run --grid --mapping both` (9 s) | **Reproduced the committed outputs** (`unified_comparison/out/*`, `site/data/unified.json`): 14 files, maximum absolute numeric difference **1.8e-15**, no non-numeric change. This reproduction check covers development months 2019-03…2022-12 only, and is not an assessment of the results. |
| `python mvp/tests/check_dashboard.py` | **Not run**: needs Playwright and a headless-browser download. |
| Causal RAG slot | **Not run, by design**: pending a model run whose reliability gates pass (see the component README). |

### demos/causal-rag-demo (@ `8293912`) and demos/causal-rag-demo-preview (@ `98a3068`)

| Check | Result |
|---|---|
| Serve each folder with a local static server; every local `src`/`href` and every data file loaded by the scripts resolves | **Passed** (6 of 6 resources each) |
| `cd pipeline && PYTHONPATH=src python -m pytest -q tests` | **Passed**: 45 tests |
| `python -m crag.cli smoke` (synthetic fixtures, heuristic backend) | **Passed**, 0 LLM calls |
| `python -m crag.cli bny-review` (re-validates the saved demo; no model calls) | **Passed**, 0 LLM calls. The only change it makes is to the `reviewed_utc` timestamp in `artifacts/bny/…reviewed_v2.json`. |
| `bench-download`, `bench-run`, `bny-run`, `bny-poc` | **Not run**: dataset downloads and LLM calls |

### Other static pages

`projects/protofin/site/` (index, backtest, backtest-live, how, alerts, desk) and `experiments/protofin-comparison/site/unified.html` were served from their own folders. All files they load resolve. Pages that need the OpenAI Pages Function (`functions/api/committee.js`) or WebGPU in the browser were not exercised.

## 5. Paths, links and configuration after relocation

| Check | Result |
|---|---|
| Code that resolves paths from its own file (`Path(__file__)…`) | All components do this. Moving them under `projects/`, `experiments/` and `demos/` changes nothing. The tests above confirm it. |
| Code that asks git for the repository root | None in runtime paths. Several scripts record `git rev-parse HEAD` as provenance (`projects/protofin/harness/desk.py`, `projects/causal-rag/src/causal_rag/audit.py`, `experiments/protofin-comparison/native_backtest/…`, `mvp/build_dashboard_data.py`). **Inside this repository they now record a `bny-capstone` commit, not the source repository's commit.** The desk dry run printed `commit ac8a806`, a consolidated-repository commit. Use REPOSITORY_SOURCES.md to map back. The code was not changed. |
| `projects/causal-rag` bootstrap target | Still clones `androidilicious/protofin` from GitHub into `projects/causal-rag/external/` (git-ignored here as well). It does not use `projects/protofin/`, which is a different commit. |
| Relative Markdown links (104 files, 98 links) | 91 resolve. **7 are broken, all inside vendored partial copies** in `experiments/protofin-comparison/native_backtest/vendor/`, which link to files that were not vendored. They were already broken in the source. |
| Fixes made to imported code | **None were needed.** The only change to imported files is removing the two Bloomberg workbooks. Everything else added is new documentation (component READMEs have a new section at the top; original text is kept below it). |

## 6. Not verified

- Any LLM-backed run (OpenAI committee, Claude CLI assessor, Ollama agents, Bedrock or Hugging Face providers), by policy.
- CauseTrace end to end, causal-rag beyond its unit tests, and any Bloomberg-dependent build, because the data was unavailable or restricted.
- Whether the published sites (protofin.pages.dev, the GitHub Pages sites) match these files. They were not visited.
- Licensing of the Garg & Fetzer claims data and the third-party pinned price files. These are documented by the source teams and were not reviewed here.

## 7. After pushing: fresh clone of the GitHub repository

Repository created private as `FarnooshMemari/bny-capstone`, with GitHub Actions disabled through the API **before** the first push. Pushed `main` and the 27 `sources/…` branches. The Actions run count after the push was 0.

| Check on a fresh `git clone https://github.com/FarnooshMemari/bny-capstone.git` | Result |
|---|---|
| Visibility | **PRIVATE** |
| `main` tree identical to the locally verified tree | **Passed** |
| 7/7 imported source SHAs are ancestors of `main`; 27/27 `sources/…` branches at their original SHAs | **Passed** |
| Original author metadata (e.g. `82abe0a` by claireoh-duke, 2026-10-18 16:43:34 -0400) | **Passed** |
| No Bloomberg workbook in the checked-out files (the only `.xlsx` is the team's signal inventory) | **Passed** |
| ProtoFin harness tests: OK (85) · causal-rag: 28 passed, 10 skipped · CauseTrace: 53 passed · causal-rag-mvp: 17 passed, cached replay leaves 0 changed files · comparison CI set: 19 passed · demo pipeline: 45 passed · both demo sites: all local assets resolve | **Passed** (same results as sections 4–5) |

Note on reading history: `git log -- <folder>` does not list the imported commits, because they recorded paths at their own repository's root. Use `git log sources/<repo>/<branch>` or the import merge's second parent (`git log <merge>^2`).

## 8. Public release assessment (2026-12-16)

The owner asked for the repository to be prepared for public release. **Outcome at assessment: kept private** (see the last row for the owner's later decision). Making it public required either rewriting preserved history or permission to redistribute Bloomberg-derived data, and both are decisions for the owner (see the README's "Public release status").

| Check | Finding |
|---|---|
| Raw Bloomberg workbooks in history | `deterministic_data1.xlsx` (introduced in ProtoFin `2d15797`, 2026-10-03, and Temp `06ca2e1`) and `deterministic_data2 - Oct26.xlsx` (ProtoFin `948f22f` and `6ed3e21`, 2026-11-02). Already removed from the current files. |
| Search for Bloomberg field names (`BN_SURVEY_MEDIAN`, `bloomberg_ticker`, `survey_*`, `actual_first`) in every commit | Found a **release-level Bloomberg survey table**, `deterministic_mvp/outputs/clean_releases.csv`: 744 releases from 2018-12 to 2026-09 for 8 Bloomberg tickers, with ticker, actual, and survey median, average, high, low, std and n. It was in the current tree under `experiments/protofin-comparison/` and in ProtoFin history (`outputs/` and `site/data/`). **Removed from the current files** in its own commit and git-ignored; it remains in history. |
| causal-rag hits | Field **names** only, in definitions (`ACTUAL_RELEASE - BN_SURVEY_MEDIAN`) and summary statistics. No Bloomberg values. No action. |
| Bloomberg-derived data still in the current files | Monthly surprise z-scores: Stage 2 panels (`model_*panel*.csv`, `stage1_macro_panel_snapshot.csv`), deterministic MVP outputs (`surprise_signals.csv`, `model_dataset.csv`, `monthly_features.csv`, `latest_*signal.json`) in both ProtoFin folders, and `surprise_z` values inside saved AP3 run records (`native_backtest/out/ap3/qwen3_runs/months/*.json`). Whether these may be redistributed depends on the Bloomberg licence terms, which have not been resolved. **Not removed**: they are inputs to the comparison and to saved results. |
| Cost of purging only the raw data (workbooks and `clean_releases.csv`) from history | **90 of 305 commits** would get new hashes: `main`, `sources/protofin/{main,deterministic-model,signal-harness,harness-page,deploy-from-action}`, and `sources/temp/{feature/unified-spytlt-comparison,backup/…}`. That would break the guarantee of preserved hashes. **Not done.** |
| Visibility | Kept **PRIVATE** at assessment time. **Later on 2026-12-16 the owner instructed that the repository be made public as it is, with history unchanged**, and it was made public. Licence permission for the Bloomberg-related material was not verified here. GitHub Actions remains disabled. |
