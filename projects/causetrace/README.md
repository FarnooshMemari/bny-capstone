# CauseTrace: consolidated-repository notes

> Added during consolidation into `bny-capstone` (2026-12-16). The original README follows below, unchanged. Paths are relative to this folder, `projects/causetrace/`.

**Source:** [claireoh-duke/CauseTrace](https://github.com/claireoh-duke/CauseTrace), branch `main` (the only branch), commit `82abe0ac1f816cff4b5c51a9c23fb5bd3dfab267` (2026-10-18), imported with full history (2 commits by claireoh-duke).

## Purpose and scope

An interactive Causal Graph RAG explorer. You ask an economics question, confirm the concepts, and CauseTrace retrieves candidate cause→effect paths from research-derived claims (Garg & Fetzer, *Causal Claims in Economics*). You can inspect the paper records behind each edge, and a local LLM can write an explanation that cites checked record IDs. Retrieved paths are candidate research connections, **not validated causal relationships**.

## Status

- Code complete for the prototype. Unit tests pass (53, on synthetic data). The frontend builds.
- **A fresh clone cannot run the app**: the claims table and FAISS index are not distributed. You build them yourself.
- This exact commit is also used by `projects/causal-rag` and ProtoFin's AP3 agents through a byte-identical vendored copy (see [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md)).

## Inputs and outputs

- **Inputs (not included):** `data/macro_claims.parquet` (~14 MB) and `indexes/kg_nodes.json` with `indexes/kg_bge_m3.faiss` (~1.7 GB), built by `notebooks/build_index.ipynb` from the [original data](https://github.com/prashgarg/CausalClaimsInEconomics), which has no published licence. You also need the BGE-M3 embedding model and Ollama with `qwen3:4b`.
- **Outputs:** interactive UI (backend `api.py` on :8000, frontend on :5173). Saved evaluation results are in `evaluation/`: `evaluation_report.md`, `evidence_audit_summary.md`, CSV metrics and charts. They can be read without running anything.

## Main files

`api.py` (FastAPI app) · `causetrace/` (`graph.py`, `paths.py`, `evidence.py`, `explain.py`, `encoder.py`, `llm.py`, `config.py`) · `frontend/` (React + Cytoscape) · `run_causetrace.sh` (start/stop/status) · `notebooks/build_index.ipynb` · `docs/TECHNICAL_GUIDE.md`.

## Setup, run and tests (from `projects/causetrace/`)

Verified on 2026-12-16 (Python 3.12; the original documents Python 3.9):

```bash
pip install pandas pyarrow networkx fastapi httpx pydantic pytest torch==2.8.0 faiss-cpu==1.13.0
python -m pytest -q tests            # 53 passed (test_stage1/4 import torch and faiss; FlagEmbedding is not needed)
cd frontend && npm ci && npm run build
```

**Not tested here** (needs the data, index and models above): `pip install -r requirements.txt`, `ollama pull qwen3:4b`, `./run_causetrace.sh start`, then open http://127.0.0.1:5173.

## Limitations

- The data and index must be rebuilt locally. Embedding 410k nodes takes a long time on a laptop.
- The evaluation covers five questions. Citation checks confirm that records are associated, not that they are semantically accurate or causally valid (stated in the original README).
- `run_causetrace.sh` expects `.venv/` inside this folder.

---

<!-- Original README from claireoh-duke/CauseTrace@82abe0a follows. -->

# CauseTrace

**Exploring Economic Causality Through Explainable AI**

CauseTrace is a Causal Graph RAG prototype that helps users explore economic relationships through research-derived knowledge graphs.

Instead of relying solely on AI-generated narratives, users can inspect candidate economic pathways and the academic evidence behind individual connections.

## Demo: How Does Inflation Affect Stock Prices?

**1. Ask**
*"How does inflation affect stock prices?"*

**2. Explore**
CauseTrace retrieves research-linked economic pathways. Example (an illustrative candidate pathway, not a validated causal chain):

`Inflation → Monetary Policy → Exchange Rates → Stock Prices`

**3. Inspect Evidence**
Click a graph connection to view the research records behind it: paper references, publication years and available research-method metadata.

**4. Explain**
A local LLM generates an evidence-linked explanation using retrieved records and checked citation IDs.

> Retrieved paths represent candidate research connections, not independently validated causal relationships.

![CauseTrace demo: Knowledge Graph, Retrieved Channels and Evidence panel for "How does inflation affect stock prices?"](docs/images/demo.png)

*The highlighted pathway is a candidate retrieved from research-derived claims. The Evidence panel shows the research record behind the selected connection.*

## How It Works

`Question → Concept Confirmation → Graph Retrieval → Evidence Inspection → AI Explanation`

- **React + Cytoscape.js**: interactive graph interface
- **FastAPI + NetworkX**: graph search and evidence retrieval
- **BGE-M3 + FAISS**: semantic concept matching
- **Qwen3:4b + Ollama**: local question parsing and explanation

## XAI Evaluation

| Metric | Result |
|---|---|
| Citation Integrity | 42/42 (100%) |
| Core Metadata Completeness | 38/38 (100%) |
| Informative Method Labels | 21/38 (55.3%) |
| Explicit Cross-paper Disclosure | 3/5 (60%) |

Citation validation confirms record association, not semantic accuracy or causal validity. The evaluation covers five economic questions.

![Evidence audit across five saved questions](evaluation/evidence_audit_figure.png)

## Quick Start

> **Not distributed with this repository:** the research dataset and the FAISS index. You generate the three runtime files yourself from the original research data. A fresh clone will not run until you have done so.

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt   # Python 3.9
(cd frontend && npm install)
ollama pull qwen3:4b                      # Ollama must be running
# generate the runtime files from the original data (see below): data/macro_claims.parquet,
#   indexes/kg_nodes.json, indexes/kg_bge_m3.faiss (~1.7 GB in total)
./run_causetrace.sh start                 # then open http://127.0.0.1:5173
```

To generate the files, obtain the original data from the [authors' repository](https://github.com/prashgarg/CausalClaimsInEconomics) and run [`notebooks/build_index.ipynb`](notebooks/build_index.ipynb), which filters the macroeconomic claims and embeds every concept with BGE-M3. Embedding takes a long time on a laptop. Prerequisites, troubleshooting and reproducibility notes: [Technical Guide](docs/TECHNICAL_GUIDE.md).

## Research Attribution & License

Built using research-derived claims from Garg & Fetzer, *Causal Claims in Economics* ([arXiv:2501.06873](https://arxiv.org/abs/2501.06873); [original data and code](https://github.com/prashgarg/CausalClaimsInEconomics)).

The original data and code are **not redistributed here**: the original repository publishes no license, so redistribution permission is unresolved.

The [MIT License](LICENSE) applies only to original CauseTrace code; third-party materials keep their own terms. Details: [Technical Guide](docs/TECHNICAL_GUIDE.md#license).
