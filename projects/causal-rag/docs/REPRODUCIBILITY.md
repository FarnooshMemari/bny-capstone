# Reproducibility and data provenance

Nothing external is committed. Every input is fetched into `external/` (git-ignored) and verified.

| Step | Command | Verifies |
|---|---|---|
| Upstreams | `causal-rag bootstrap` | ProtoFin HEAD = `5d845e2…`, clean tracked tree; vendored CauseTrace = upstream `82abe0a` git blobs (7 files) |
| Pinned inputs | (inside bootstrap) ProtoFin `fetch_pinned_inputs.py` for the 5 manifests in `configs/upstreams_v1.json` | SHA-256 of every file; a mismatch is a hard stop |
| Graph libraries | (inside bootstrap) ProtoFin `build_ap3_libraries` | Byte-identical rebuild check |
| Bloomberg events | `CAUSAL_RAG_BLOOMBERG_XLSX=… causal-rag import-bloomberg` | Workbook SHA-256 `646659…` (the file that built ProtoFin's canonical panel); the event table reproduces `model_scoring_panel_E4_meanrule.csv` (1,108 cells, max diff 1.8e-15); release dates match ALFRED vintages (7/8 indicators checkable, 0 exceptions) |
| Documents | `causal-rag corpus fetch` then `causal-rag corpus build` | ProtoFin fetcher (2 s gap, logged SHA-256), document-printed release times, canaries, PIT audit over 95 decision times |

## Restricted data

- The Bloomberg workbook is used only from a local path given by `CAUSAL_RAG_BLOOMBERG_XLSX`.
  - The derived event table (`external/derived/bloomberg_release_events.parquet`) is git-ignored.
  - Committed outputs contain only summary statistics: coefficients, p-values and counts. No raw actual or consensus values are committed.
- Garg & Fetzer claim shards have no published licence. They are fetched for local research use and never committed.
- Fed, Census and BLS documents are US government works, but the raw corpus still stays out of git (ProtoFin policy).

## Reproduction notes

- **Corpus re-fetch (2026-11-04) vs ProtoFin's 2026-10-29 manifest** (`outputs/documents/corpus_rebuild_check.json`):
  - `available_at` and the URL are identical for all 474 documents.
  - Fed HTML bytes differ in the page template; the extracted text is identical except for one FOMC minutes page.
  - Census PDF bytes are identical. The extracted text differs in 95 PDFs, from the PDF-extraction library version (pypdf 6.10.1 here).
- **Dependencies** are pinned exactly in `pyproject.toml` and `uv.lock` (Python 3.12).
- **Seeds:** statistics use seed `20261104`. Agent seeds and temperatures are ProtoFin's `limits_v1.json`.
- **Bloomberg source:** the original SharePoint file `deterministic_data2 - Oct26.xlsx` was not opened, since it needs a Duke login. The verified local copy is `deterministic_data2_policy_extended_COPY.xlsx`. Its `policy_extension_method` sheet records Oct26 as its source, with the original sheets unmodified.

## Fed funds futures gap

FF_FUTURES_6M is ProtoFin's Testing Agent mediator, defined as 100 − PX_SETTLE of the CME 30-day fed funds contract for month(d)+6, daily. It is still unavailable. A Bloomberg export was requested (ProtoFin `BLOOMBERG_FED_FUNDS_FUTURES_REQUEST_2026-10-28.md`); `import_ff_futures.py` validates it.

The workbook's `policy_6m_extended` series is **not equivalent**:

| Property | FF_FUTURES_6M (required) | `policy_6m_extended` (workbook) |
|---|---|---|
| Frequency | daily | month-end only |
| Field | `PX_SETTLE` | Bloomberg value 2019-09+; before that, PyFedWatch ZQ **Close**, "not independently verified as official CME settlement" |
| Contract | day's month + 6 | decision month + 6 |
| Source 2000-01 … 2019-08 | Bloomberg | reconstructed from a public GitHub archive |
| Use in the mediator test | 36-month daily reference distribution | impossible: too few observations |

On the 2019-09 … 2023-08 overlap the reconstruction tracks Bloomberg closely (correlation 0.9988, MAE 8.3 bp). It is still a different, partly unverified instrument at a different frequency, so it is not substituted.

Phase 1's empirical edge tests do not use FF_FUTURES_6M. The Testing Agent reports it as `unavailable`. ProtoFin's `reduced_evidence_policy_proxy` variant (2y minus 4-week bill) remains a labelled sensitivity option only.
