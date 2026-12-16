# Architecture

Phase 1 evaluates the empirical credibility of historical macro-financial causal pathways. It does not forecast, allocate or score investment performance (Phase 2).

```mermaid
flowchart LR
  subgraph Upstreams["Pinned upstreams (external/, git-ignored)"]
    PF["ProtoFin @ 5d845e2<br/>AP3 agents, loaders, fetchers"]
    CT["CauseTrace @ 82abe0a<br/>(vendored in ProtoFin, verified blob-for-blob)"]
    DATA["Pinned inputs (SHA-256)<br/>SPY/IEF/LQD, DGS10, DGS2, BAA10Y, VIX, claims graph"]
    BBG["Bloomberg workbook (restricted, local only)"]
    DOCS["Fed + Census documents<br/>(BLS blocked: HTTP 403)"]
  end
  subgraph CR["causal-rag (this repo)"]
    A["adapters/<br/>protofin.py · causetrace.py"]
    D["data/<br/>pit.py · market.py · bloomberg.py"]
    H["agents/<br/>Hypothesis + Testing Agent (reused)<br/>reliability.py"]
    R["retrieval/<br/>documents.py"]
    V["validation/<br/>events · edges · paths · stats"]
    P["pipeline/<br/>historical · demo · context"]
  end
  PF --> A
  CT --> A
  DATA --> D
  BBG --> D
  DOCS --> R
  A --> H
  A --> R
  D --> V
  H --> P
  R --> P
  V --> P
  P --> OUT["Validated evidence JSON<br/>hypotheses · KG paths · documents · edge/path tests<br/>provenance · limitations · abstention"]
```

## One decision month

```
decision month m  ->  cutoff T = 20:00 America/New_York on m's last common SPY/IEF/LQD trading day
  1. Hypothesis Agent (ProtoFin AP3, protocol 1.1)   frozen event packet; CauseTrace vintage year(T)-1; <= 6 signed hypotheses
  2. Testing Agent   (ProtoFin AP3 + causal-rag-mvp)  rival paths, balanced BM25 retrieval, verbatim-quote validation, rubric, 3 seeds
  3. Document retrieval (this repo)                   official documents with available_at < T; supporting / contradicting; coverage
  4. Empirical validation (this repo)                 registered mechanism, hypothesis's own signs, events complete by T
  5. Assessment (this repo)                           Supported / Contradicted / Insufficient + explicit abstention
```

## Module map

| Module | Role | Reuses |
|---|---|---|
| `adapters/protofin.py` | Pinned checkout, commit and cleanliness check, CauseTrace blob check, ProtoFin's fetcher and library builder | ProtoFin `fetch_pinned_inputs.py`, `build_ap3_libraries.py` |
| `adapters/causetrace.py` | Graph vintages, path search, edge evidence, mechanism node confirmation | ProtoFin `graph_vintage`, `library`; CauseTrace `paths`, `evidence`, `GraphStore` |
| `data/pit.py` | Point-in-time panel: every value carries `available_at`; views and `require` guards | — (new) |
| `data/market.py` | Daily SPY/IEF/LQD, UST10Y, UST2Y, IG_SPREAD proxy, VIX; decision calendar | ProtoFin stage2 price splice, `mediator_data.load_series` (ALFRED-aware) |
| `data/bloomberg.py` | Release events (actual, median, surprise, prior-12 z); reproduces canonical panel; ALFRED date check | ProtoFin notebook rule, verbatim |
| `agents/causal_rag_agents.py` | Runs ProtoFin's replay loop, output redirected here | `ap3_dev_replay.run_agents` and everything below it |
| `agents/reliability.py` | G3b re-score, G3a record, added hypothesis-quality checks, mock pipeline check | ProtoFin gates and G3b scorer |
| `retrieval/documents.py` | Strict cutoff filter, supporting/contradicting retrieval, citations, family coverage | ProtoFin corpus, causal-rag-mvp BM25 |
| `validation/events.py` | Event samples (release-day windows, all-day samples), `complete_at` per row | — (new) |
| `validation/edges.py` | Edge estimate, placebos, permutation, robustness, walk-forward, classification | — (new; extends ProtoFin's directional mediator tests) |
| `validation/paths.py` | All mechanisms at one cutoff, Holm family, mediation, competing explanations, path classification | — (new) |
| `pipeline/historical.py` | Joins agents, KG, documents and validation into the output record | — |
| `pipeline/demo.py` | Development demonstration and walk-forward table | — |

Configuration lives in `configs/` and is versioned: `protocol_v1.json` (windows, cutoff, sealed date), `upstreams_v1.json` (pins), `mechanisms_v1.json` (KG concepts and observables), `validation_criteria_v1.json` (classification thresholds, registered before estimation), `agents_v1.json` (provider, variant).
