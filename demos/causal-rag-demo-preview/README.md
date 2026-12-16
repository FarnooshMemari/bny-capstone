# Causal RAG demo preview

> Written during consolidation into `bny-capstone` (2026-12-16). The source repository had no README.

**Source:** [FarnooshMemari/causal-rag-demo-preview](https://github.com/FarnooshMemari/causal-rag-demo-preview), branch `main`, commit `98a3068d9dcd098fcfbe3d9ffa8178797bfa59b2` (2026-10-15; one commit), imported with full history.

## Purpose

A **static copy** of the Causal RAG research viewer from `causal-rag-demo` branch `research-benchmarks` @ `8293912`. It was made so that version could be published on GitHub Pages (https://farnooshmemari.github.io/causal-rag-demo-preview/) while the original repository's Pages site kept serving its older `main`.

11 of its 12 files are byte-identical to [`demos/causal-rag-demo/`](../causal-rag-demo/); the extra file is `.nojekyll`. It has **no code of its own and no pipeline**. It displays saved results only (`results.json`, `artifacts/`), with no backend and no model calls.

## View it

Verified on 2026-12-16. All local assets load:

```bash
cd demos/causal-rag-demo-preview && python -m http.server 8000    # open http://localhost:8000
```

## Files

`index.html`, `main.js`, `explorer.js`, `style.css` (site) · `results.json` (original v1/v2 BNY record) · `artifacts/index.json`, `artifacts/bny/*.json`, `artifacts/benchmarks/*.json` (saved run outputs).

## Tests and limitations

There are no tests: it is a static copy. For what the results mean and their limits, see [`demos/causal-rag-demo/README.md`](../causal-rag-demo/README.md). If the two folders ever diverge, `demos/causal-rag-demo/` is the source.
