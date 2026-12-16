# Logging and audit trail

Every CLI command that touches data, agents or validation (`bootstrap`, `import-bloomberg`, `corpus`, `validate`, `sensitivity`, `run`, `reliability`, `demo`) opens one **run**. Its run id is printed to stderr, and everything it does goes to `outputs/logs/<run_id>/`. The folder is git-ignored, so logs stay local.

| File | Contents |
|---|---|
| `pipeline.jsonl` | Run start and end; upstream pins; per-series rows, date range, sealed-window check and median availability lag; Bloomberg checks (hashes and counts only); KG paths and paper citations per hypothesis; document PIT filtering (total, eligible, not yet public, canaries); supporting and contradicting chunk ids, URLs and timestamps; final decisions with exact abstention reasons; demo steps |
| `agents.jsonl` | Hypothesis Agent input (triggers, packet hash, library hash), every turn (action, tool, args, forced-final flag, cache hit, token usage), every KG tool call (duplicates flagged), each hypothesis. Testing Agent decision per hypothesis: per-seed statuses, agreement, rivals and their validity, number of quotes, **rejected citations** (invalid quotes, downgraded labels), mediator tests, evidence pool. Reliability gate results |
| `validation.jsonl` | Every edge test at every cutoff: β, HAC SE, t, p, CI90/CI95, n, HAC lags, controls, Holm p, permutation p, placebos, robustness, walk-forward summary, classification, unmet criteria, and **PIT counts** (rows built, complete by cutoff, excluded after cutoff, dropped for missing data). Path tests with mediation and competing explanations. Sensitivity audits |
| `errors.jsonl` | Every exception, with type, message and traceback, including failed runs. Agent failures (invalid model output) are also logged here |
| `summary.json` | Status, duration, causal-rag commit and dirty flag, upstream pins, SHA-256 of every config, event counts by stream and stage, errors, decision months, decision tally, hypothesis artifacts, token totals, cost in USD (0 for mock and local inference; the CostGuard ledger value for paid providers) |
| `hypotheses/<hypothesis_id>.json` | The full structured record of one hypothesis: KG paths, Testing Agent result, documents, every empirical edge and path result, assessment, provenance. It can be analysed without rerunning the agents |

Every line carries `run_id`, `ts_utc`, `stream`, `stage`, `event`, `status`. Timed stages add `duration_s`, and lines add `decision_month`, `hypothesis_id`, `mechanism_id`, `test_id` or `path_ids` where they apply.

## Guarantees (tested in `tests/test_audit.py`)

- **No effect on results.** Logging only reads values, and it is a no-op without an active run. Validator output is byte-identical with and without logging.
- **Redaction before writing:**
  - Secrets are removed by key (api_key, authorization, password, token, …) and by value pattern (GitHub, HF and AWS tokens, `Bearer …`). E-mail addresses are removed too, which covers the BLS contact.
  - **Restricted Bloomberg values** (actual, consensus, surprise, survey fields, policy rates) are never logged.
  - **Document text, quotes, prompts and raw replies** are replaced by `{sha256, chars}`. Bloomberg data is logged only as hashes and counts.
- **Failures are recorded.** An exception inside a stage is written to `errors.jsonl` and the stream, the summary is marked `failed`, and the exception is re-raised.
- **Artifacts match the trace.** Each `hypotheses/<id>.json` assessment equals the `decision` event for that id (integration test).

## Example trace

From `causal-rag demo`, run `20261104T161243Z-044fbf`, hypothesis `2021-05-H1`. The agent output in this run is from the engineering mock and is not a finding. Lines are trimmed to the fields shown.

```jsonl
{"run_id": "20261104T161243Z-044fbf", "ts_utc": "2026-11-04T16:12:44.357954+00:00", "stream": "pipeline", "stage": "data", "event": "upstream_pins", "status": "ok", "protofin_commit": "5d845e2cabf33b58c185a580c287de28507f45eb", "causetrace_commit": "82abe0ac1f816cff4b5c51a9c23fb5bd3dfab267"}
{"stream": "pipeline", "stage": "data", "event": "series", "series": "UST10Y", "rows": 15235, "first": "1962-01-02", "last": "2022-12-30", "last_before_seal": true, "available_at_lag_median_h": 42.0}
{"stream": "agents", "stage": "hypothesis_agent", "event": "turn", "decision_month": "2021-05", "model": "engineering-mock (no model)", "turn": 0, "action": "tool", "tool": "search_nodes", "usage": {}}
{"stream": "pipeline", "stage": "kg", "event": "hypothesis_paths", "hypothesis_id": "2021-05-H1", "graph_vintage": 2020, "path_ids": ["p2020-cf268a3d364b"], "paths": {"p2020-cf268a3d364b": ["inflation", "monetary policy", "output", "stock returns"]}, "citations": [{"paper_id": "DP9763", "year": 2013, "evidence_class": "unspecified_method"}, {"paper_id": "w0901", "year": 1982, "evidence_class": "theoretical"}, {"paper_id": "w1117", "year": 1983, "evidence_class": "theoretical"}, {"paper_id": "w1117", "year": 1983, "evidence_class": "theoretical"}, {"paper_id": "DP205", "year": 1987, "evidence_class": "theoretical"}, {"paper_id": "DP205", "year": 1987, "evidence_class": "theoretical"}, {"paper_id": "w2333", "year": 1987, "evidence_class": "theoretical"}, {"paper_id": "w2333", "year": 1987, "evidence_class": "theoretical"}]}
{"stream": "agents", "stage": "testing_agent", "event": "decision", "hypothesis_id": "2021-05-H1", "testing_status": "Insufficient", "run_statuses": ["Insufficient", "Insufficient", "Insufficient"], "rejected_citations": [{"seed": 1, "edge_id": "H:SPY", "side": "contradicting_evidence", "chunk_id": "not-supplied#c000", "citation_status": "chunk_not_supplied"}, {"seed": 1, "edge_id": "H:SPY", "downgraded": "contradicted -> insufficient_evidence"}, {"seed": 2, "edge_id": "H:SPY", "side": "contradicting_evidence", "chunk_id": "not-supplied#c000", "citation_status": "chunk_not_supplied"}, {"seed": 2, "edge_id": "H:SPY", "downgraded": "contradicted -> insufficient_evidence"}, {"seed": 3, "edge_id": "H:SPY", "side": "contradicting_evidence", "chunk_id": "not-supplied#c000", "citation_status": "chunk_not_supplied"}, {"seed": 3, "edge_id": "H:SPY", "downgraded": "contradicted -> insufficient_evidence"}], "is_mock": true}
{"stream": "pipeline", "stage": "documents", "event": "pit_filter", "cutoff": "2021-05-28 20:00:00-04:00", "chunks_total": 9954, "eligible": 5590, "excluded_not_yet_public": 4361, "canaries_excluded": 3}
{"stream": "pipeline", "stage": "documents", "event": "evidence", "hypothesis_id": "2021-05-H1", "coverage": "missing_family", "families_missing": ["bls_cpi"], "eligible_chunks": 5590}
{"stream": "validation", "stage": "edge_test", "event": "estimate", "cutoff": "2021-05-28 20:00:00-04:00", "test_id": "M1.E1", "expected_sign": 1, "pit": {"rows_built": 93, "rows_complete_by_cutoff": 74, "rows_excluded_after_cutoff": 19, "dropped_missing": 2}, "beta": 0.6867, "se_hac": 0.3762, "p": 0.0723, "p_holm": 0.0881, "n": 74, "classification": "Insufficient", "reasons": ["holm_significant", "permutation_significant", "placebos_pass"]}
{"stream": "pipeline", "stage": "decision", "event": "final", "status": "abstain", "decision_month": "2021-05", "hypothesis_id": "2021-05-H1", "empirical_classification": "Insufficient", "abstain": true, "reasons": ["empirical evidence insufficient under the registered criteria"]}
```

The `pit` block shows the point-in-time rule at work. At the 2021-05 cutoff, 19 of the 93 CPI events in the full development sample had not yet occurred or completed (all their inputs public) by the cutoff, so the estimate used 74.
