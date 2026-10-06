# Causal RAG MVP: feasibility summary

Duke × BNY capstone · reviewed 2026-10-06 · from saved results only (`reports/FREEZE.sha256`); frozen experiment artifacts unchanged

**Question:** can a predefined economic graph guide point-in-time retrieval and traceable edge assessments? Causality and portfolio performance are out of scope.

## Setup

- **Event:** Census advance retail sales for July 2023, released 2023-08-15 08:30 EDT. Actual +0.7% m/m against a +0.4% consensus.
- **Cutoff:** 2023-08-15 10:00 EDT (14:00 UTC).
- **Corpus:** 19 pre-cutoff primary documents (statistical releases, Fed publications, six 8-Ks), plus 3 post-cutoff filter tests. 364 chunks, 281 eligible.
- **Retrieval:** BM25, 20-chunk budget each. Ordinary: one broad query. Graph-guided: 4 chunks × 5 edge queries.
- **Assessor:** an LLM labels edges supported, contradicted or insufficient_evidence; code checks quotes are verbatim.
- **Cost:** $1.3370356 over 53 calls, summed from unrounded CLI-reported amounts.

## Findings

1. **Time filter.** No post-cutoff chunks were retrieved; unfiltered, 8 would have been. D01 (08:30) stayed eligible. A session re-check was reported as 16/16 passed, but is unverifiable because its execution log is unavailable (`reports/verification/PROVENANCE.md`). This tests filter logic, not timestamp correctness, and cannot remove the model's training knowledge.
2. **v1 E1 definition error.** The v1 target "expected earnings / revenues" let realised sales count. Graph-guided v1 labelled E1 supported from McDonald's Q2 revenue and called Home Depot's falling sales contradiction, though weak demand with weak results fits the edge's sign.
3. **Exploratory v2 correction.** E1 was redefined as consumer demand → forward earnings guidance, with explicit criteria. Pre-release documents count as context. Designed after inspecting v1, so not an independent test; v1 preserved.
4. **Coverage audit (provisional).** No qualifying link was found in the reviewed material. Coca-Cola credited its guidance raise to "first half results" and resiliency, without an explicit demand attribution in that passage. No saved systematic audit covers all searchable and omitted text, so absence throughout the corpus is not established. A corpus limitation is a possible explanation, not a verified finding.
5. **Real-data v2.** 3/3 insufficient_evidence in each condition; 21/21 quote occurrences valid (ordinary: 3 + 3 + 3 = 9; graph-guided: 4 + 4 + 4 = 12). Count all supporting, contradicting and context evidence entries across six real-data assessments, retaining repeats and excluding synthetic tests; all 21 entries are context evidence. Repeat agreement is not correctness. This is an abstention observation, not validation against human ground truth.
6. **Synthetic tests.**
    - r1: 2/3 PASS. The explicit-support fixture was discounted as "not a real document".
    - r2: 3/3 PASS. A test-design revision made after seeing r1: an added instruction to treat fictional statements as given premises, not assess authenticity. Expected labels were recorded before r2 calls and kept out of assessor inputs; this does not make r2 an independent test designed before r1. Each fixture was assessed once.

   Both test interpretation of controlled text, not real documents.

## Feasible

The saved case demonstrates a corpus with recorded timestamp evidence, future-document exclusion, checkable chunk-level citations, and observed repeat agreement and abstention. These do not establish label correctness or absence of evidence throughout the corpus. Synthetic expected labels were recorded before calls; r2 instructions were revised after r1 results.

## Unproven

- **Semantic support.** Quote validation shows that a quote exists, not that it supports the edge; v1's valid quotes were misapplied.
- **False-negative risk.** Unresolved: no real supporting passage has been tested, and r2 passed only once the authenticity check was switched off.
- **Meaning of "contradicted".** Edges are conditional. "Contradicted" means the antecedent held (stronger demand) but the expected effect failed, with an offsetting mechanism stated. It does not mean the mechanism is false in general.
- **Also not established:** causal identification, any portfolio benefit, graph-guided superiority, human-reviewed labels, and generalisation beyond one event.

## Saved status reconciliation

`outputs/v2_e1/retrieval_and_status.json` is frozen and retains stale PENDING entries. The separate `outputs/v2_e1/retrieval_and_status_reviewed.json` preserves its retrieval data and records six completed assessments, checked against their existing caches. No experiment outputs or freeze hashes were changed.

## Next experiment

Fix an event-selection rule, then select a second retail-sales event before examining its documents. Before model calls, freeze the v2 criteria and queries; have a reviewer identify a real pre-cutoff passage explicitly tying improved guidance to stronger consumer demand and record its expected label outside assessor inputs. Use 3 repeats per condition. Disclose any screening or event replacement if no qualifying passage is found.

**Pass:** E1 gets the expected label, citing that passage, in both retrieval conditions.
