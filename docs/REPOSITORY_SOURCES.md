# Repository sources

This file maps every folder in this repository to the repository, branch and commit it was imported from. It also lists the other branches of those repositories and where they are kept.

All imports used `git subtree add` **without `--squash`**. The original commits are part of this repository's history: their hashes, authors, author dates and messages are unchanged. Each import is a merge commit whose second parent is the original source commit. Only those merge commits and the documentation commits that follow were made in this repository.

The source repositories were read on 2026-12-16 and were not modified.

## Imported folders

| Folder | Source repository | Imported branch | Imported commit (full SHA) | Commits in imported history |
|---|---|---|---|---|
| [`projects/protofin/`](../projects/protofin/) | [androidilicious/protofin](https://github.com/androidilicious/protofin) | `main` (default) | `e7cd79d8d7fbf267fd5ba327f82b1e30cf038d03` (2026-12-16) | 125 |
| [`projects/causetrace/`](../projects/causetrace/) | [claireoh-duke/CauseTrace](https://github.com/claireoh-duke/CauseTrace) | `main` (default) | `82abe0ac1f816cff4b5c51a9c23fb5bd3dfab267` (2026-10-18) | 2 |
| [`projects/causal-rag/`](../projects/causal-rag/) | [FarnooshMemari/causal-rag](https://github.com/FarnooshMemari/causal-rag) (private) | `main` (default) | `9e0bef27c4297930e887f9a61d8936298d6b5e1d` (2026-11-04) | 2 |
| [`experiments/causal-rag-mvp/`](../experiments/causal-rag-mvp/) | [FarnooshMemari/causal-rag-mvp](https://github.com/FarnooshMemari/causal-rag-mvp) (private) | `main` (default) | `389f826bd86dc5b91f30783b0992139d350c9ffc` (2026-10-06) | 3 |
| [`experiments/protofin-comparison/`](../experiments/protofin-comparison/) | [FarnooshMemari/Temp](https://github.com/FarnooshMemari/Temp) | `feature/unified-spytlt-comparison` (**not** the default branch) | `85a83a180a106e3641a2a0da0361a75c8f0f3fa1` (2026-10-30) | 5 |
| [`demos/causal-rag-demo/`](../demos/causal-rag-demo/) | [FarnooshMemari/causal-rag-demo](https://github.com/FarnooshMemari/causal-rag-demo) | `research-benchmarks` (**not** the default branch) | `82939129458cc4a67eeb4c4eca91f793e6375be7` (2026-10-15) | 4 |
| [`demos/causal-rag-demo-preview/`](../demos/causal-rag-demo-preview/) | [FarnooshMemari/causal-rag-demo-preview](https://github.com/FarnooshMemari/causal-rag-demo-preview) | `main` (default) | `98a3068d9dcd098fcfbe3d9ffa8178797bfa59b2` (2026-10-15) | 1 |

ProtoFin `main` is still updated every weekday by its `protofin-bot` workflow. This repository holds a snapshot at `e7cd79d`. Later upstream commits can be brought in with `git subtree pull --prefix=projects/protofin https://github.com/androidilicious/protofin.git main` (no `--squash`).

### Why two imports use a non-default branch

- **Temp.** `main` (`5dbda34`) has only a placeholder README that says the work is on `feature/unified-spytlt-comparison`. The implementation, results and tests are on that branch. `main` is an ancestor of the imported commit, so it is included.
- **causal-rag-demo.** `main` (`5ec2a75`, the first recorded demo, still the source of the GitHub Pages site) is an ancestor of `research-benchmarks`. `research-benchmarks` adds the redesigned dashboard, the benchmark artifacts and the offline `pipeline/`. `causal-rag-demo-preview` is a static copy of this branch's site. Importing `research-benchmarks` therefore includes both versions.

## Every source branch, preserved under `sources/…`

Every branch of every source repository is also kept as a branch named `sources/<repository>/<branch>` in this repository, pointing at the exact original commit. "In imported tree" means the commit is an ancestor of the imported commit, so its content is part of the history of the folder above. "Preserved only" means the branch has work that is **not** in the folder's current files; it is kept so that work and its authorship are not lost.

| Preserved branch in this repository | Original SHA | Last commit | Relationship |
|---|---|---|---|
| `sources/protofin/main` | `e7cd79d8d7fbf267fd5ba327f82b1e30cf038d03` | 2026-12-16 | Imported as `projects/protofin/` |
| `sources/protofin/master` | `d9990b5efb5e4d5cd18fc3ba2a6358d010f54e1b` | 2026-09-22 | In imported tree (initial commit) |
| `sources/protofin/approach-1-committee-black-litterman` | `cdf2e71a1958c2e91bf273dc32ea9348d709dac8` | 2026-09-25 | In imported tree |
| `sources/protofin/backtest` | `5d845e2cabf33b58c185a580c287de28507f45eb` | 2026-10-30 | **Preserved only.** 70 commits not in `main`: `native_backtest/` (AP1/AP2/AP3 native backtests, Causal RAG "AP3" agents), `stage2/` evaluation, `mvp/` dashboard. **`projects/causal-rag` pins this exact commit.** A near-copy of it is in `experiments/protofin-comparison/` (see below). |
| `sources/protofin/level-playing-field` | `3e4571624953a5560a2563f12508792e1609469b` | 2026-10-30 | **Preserved only.** Branches from the `backtest` line at `9456b27` (2026-10-29; `backtest` then adds 5 commits, this branch 8) and adds `level_playing_field/`: one-month Jev/Committee comparison on SPY/TLT and a three-fund variant. A sibling of Temp's `unified_comparison/` (`collect_1m.py` is byte-identical; configs, runner and README differ). |
| `sources/protofin/decision-support` | `39bd1221357de8ad83a4a541e99aab7b26f871ca` | 2026-11-05 | **Preserved only.** `level-playing-field` plus `decision_support/` and a support page. |
| `sources/protofin/native-backtest` | `fcbef281e720fcb8531a4b85f8ef4c1a9a3ec54d` | 2026-10-28 | **Preserved only.** Ancestor of `backtest` (earlier state of the same line). |
| `sources/protofin/stage2-evaluation-mvp` | `af388ff92a38a9f1d17b7b7dbafd597313081ec8` | 2026-10-28 | **Preserved only.** Ancestor of `native-backtest` and `backtest`: Stage 2 evaluation proposal and scoring. |
| `sources/protofin/approach-2` | `2b5fd63d98e97d3ad7abcb92168db9425e4ac65b` | 2026-10-31 | **Preserved only.** Committee approach with saved committee cache. A subset is vendored in `experiments/protofin-comparison/native_backtest/vendor/protofin_approach-2_ce063b8/`. |
| `sources/protofin/deterministic-model` | `381575bc0c675c842c570a79702973ab7e20c4d7` | 2026-11-05 | **Preserved only.** 20 commits after the deterministic model was merged into `main` (updated experiments; large JSON outputs). |
| `sources/protofin/fix/deterministic-backtest` | `3d5586975bc8d07f5eec7b7ea6859ebb0f2d5087` | 2026-10-26 | **Preserved only.** One commit: Excel date and payroll import fixes. |
| `sources/protofin/feature/jev` | `cdd26ce5b50cc646009df58aa56e72bf75a7a925` | 2026-10-27 | **Preserved only.** One commit: `/jev/` page replaying saved Jev answers. |
| `sources/protofin/feature/empirical-view-uncertainty` | `95fbae68d50377dbdfe56c20722b8d528b73ed78` | 2026-09-30 | **Preserved only.** One commit: view uncertainty from repeated committee runs. |
| `sources/protofin/signal-harness` | `93932ca09b1f05e98a91563677334e39483c199c` | 2026-11-19 | **Preserved only.** 3 commits after the harness was merged (`main` has the merged PR #4). |
| `sources/protofin/harness-page` | `a90c12c2153e018235a015cc21085c73cfd10743` | 2026-11-19 | **Preserved only.** 1 commit; the merged form is PR #5 in `main`. |
| `sources/protofin/deploy-from-action` | `b63e8e5322e45ac1e5e0ec09e22ddf747793a8e8` | 2026-11-19 | **Preserved only.** 1 commit; the merged form is PR #6 in `main`. |
| `sources/protofin/ap3-qwen3-runs` | `0b678380d3274f724aa7d2a2480ecec8e791e566` | 2026-10-29 | **Preserved only.** Orphan branch (no shared history with `main`): saved qwen3:4b AP3 run records for 95 development months (`qwen3_runs/`). This is the real-model run whose reliability gates failed (see `projects/causal-rag/docs/LIMITATIONS.md`). |
| `sources/causetrace/main` | `82abe0ac1f816cff4b5c51a9c23fb5bd3dfab267` | 2026-10-18 | Imported as `projects/causetrace/` |
| `sources/causal-rag/main` | `9e0bef27c4297930e887f9a61d8936298d6b5e1d` | 2026-11-04 | Imported as `projects/causal-rag/` |
| `sources/causal-rag-mvp/main` | `389f826bd86dc5b91f30783b0992139d350c9ffc` | 2026-10-06 | Imported as `experiments/causal-rag-mvp/` |
| `sources/temp/feature/unified-spytlt-comparison` | `85a83a180a106e3641a2a0da0361a75c8f0f3fa1` | 2026-10-30 | Imported as `experiments/protofin-comparison/` |
| `sources/temp/backup/unified-before-rag-fix-20261030` | `600cc95545ba14d228de332203e6ff387334f0c2` | 2026-10-30 | In imported tree (parent of the imported commit) |
| `sources/temp/main` | `5dbda34e0bfeb50b0f18c42c467cc7bc0ccc076a` | 2026-10-30 | In imported tree (placeholder README only) |
| `sources/temp/gh-pages` | `ae5e5c4d5229fd6dda75252d66b50ba404b9559a` | 2026-10-30 | **Preserved only.** Built static site published to GitHub Pages from Temp commit `06ca2e1`. Generated output, no source code. |
| `sources/causal-rag-demo/research-benchmarks` | `82939129458cc4a67eeb4c4eca91f793e6375be7` | 2026-10-15 | Imported as `demos/causal-rag-demo/` |
| `sources/causal-rag-demo/main` | `5ec2a7551cb0f961836b44e3a0f4e35b64d8bc52` | 2026-10-06 | In imported tree (first recorded demo) |
| `sources/causal-rag-demo-preview/main` | `98a3068d9dcd098fcfbe3d9ffa8178797bfa59b2` | 2026-10-15 | Imported as `demos/causal-rag-demo-preview/` |

No source repository had tags.

To work with a preserved branch: `git switch -c my-work sources/protofin/backtest`. Its files are at the original repository's root layout, not under `projects/`.

## Where `experiments/protofin-comparison` came from

The Temp repository was created on 2026-10-30 as a staging copy. Its history is five commits by one author. **The ProtoFin code in it was copied without history**:

- `06ca2e1 Add Protofin codebase`: 146 of 148 files are byte-identical to ProtoFin `deterministic-model` commit `f643f89` (2026-10-03).
- `85a83a1 Restore unified comparison…`: 677 of the 748 files at the imported commit are byte-identical to ProtoFin `backtest` at `61d0dc0` (2026-10-29).

The work that exists **only** in Temp is `unified_comparison/`, `native_backtest/ap3_spytlt/`, `site/unified.html`, `site/data/unified.json`, `CAUSAL_RAG_HARDENING.md`, `BACKTEST.md` and `GITHUB_UPLOAD.md`, plus edits to `README.md`, `.env.example`, `.gitignore` and `site/data/signals.json`. The ProtoFin files it contains were written by the ProtoFin team; their original commits and authors are on `sources/protofin/backtest` and `sources/protofin/deterministic-model` in this repository.

## Not migrated

Only Git history was imported. **Issues, pull requests, PR reviews and comments, releases, GitHub Actions run history, repository secrets and variables, GitHub Pages and Cloudflare Pages settings, wikis, and branch protection were not migrated.** They remain in the original repositories. ProtoFin's merged pull requests appear here only as commits: #2 and #3 as merge commits, #4–#6 as squashed commits whose subjects end in the PR number.
