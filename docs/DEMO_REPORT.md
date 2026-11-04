# Phase 1 development demonstration

Generated 2026-11-04T16:12:45 UTC by `causal-rag demo` (agent provider: `engineering_mock`). Development and training data only; the protected window 2023-01..2026-08 was never opened.

> Agent outputs below come from the deterministic **engineering mock** and are wiring checks, **not findings**. Empirical classifications are computed from real historical data. None of them establishes causation.

## Components executed

| Component | Executed | Seconds |
|---|---|---|
| upstream_pins | yes | 0.1 |
| pinned_inputs_hash_check | yes | 0.2 |
| bloomberg_events | yes | 0.0 |
| kg_mechanism_confirmation | yes | 9.9 |
| document_ingestion | yes | 0.0 |
| document_retrieval_examples | yes | 1.2 |
| empirical_validation_training_end | yes | 2.8 |
| empirical_validation_development_end | yes | 1.1 |
| walkforward_development | yes | 0.4 |
| sensitivity_M1_development_end | yes | 0.2 |
| pipeline_2019-07 | yes | 5.4 |
| pipeline_2020-08 | yes | 6.7 |
| pipeline_2021-05 | yes | 8.3 |
| reliability | yes | 0.8 |

## Provenance and data checks

- ProtoFin `5d845e2` checked out clean; CauseTrace `82abe0a` verified blob-for-blob (7 files).
- Pinned inputs re-hashed: `stage2_data_snapshot_manifest_v3_2026-10-27.json` 12 OK / 0 mismatch; `ap3_mediator_manifest_v1.json` 2 OK / 0 mismatch; `ap3_mediator_manifest_v2.json` 3 OK / 0 mismatch; `ap3_claims_manifest_v1.json` 3 OK / 0 mismatch; `native_data_manifest_v1.json` 2 OK / 0 mismatch.
- Bloomberg workbook SHA-256 `646659645244…` matches the pin. Event table reproduces ProtoFin's canonical panel: 1108 cells, max |diff| 1.8e-15, 0 missingness mismatches.
- Release dates vs ALFRED vintages: ahe 97/97, core_cpi 97/97, cpi 97/97, industrial_production 97/97, ism_manufacturing unchecked, nfp 97/97, ppi 97/97, retail_sales 97/97.

## Knowledge-graph confirmation (CauseTrace vintages)

| Mechanism @ vintage | Edge | Paths | Direct | Max papers | Example path |
|---|---|---|---|---|---|
| M1@2018 | M1.E1 | 85 | 2 | 10 | inflation → output gap → inflation dynamics → bond yields |
| M1@2018 | M1.E2 | 42 | 1 | 6 | interest rates → output → government spending → long-term interest rates |
| M1@2021 | M1.E1 | 97 | 2 | 11 | inflation → output gap → inflation dynamics → bond yields |
| M1@2021 | M1.E2 | 49 | 1 | 6 | interest rates → output → government spending → long-term interest rates |
| M2@2018 | M2.E1 | 16 | 0 | 6 | credit conditions → consumption → interest rates → risk premia |
| M2@2018 | M2.E2 | 18 | 0 | 5 | credit spreads → economic activity → monetary policy → risk premia |
| M2@2021 | M2.E1 | 23 | 0 | 6 | credit conditions → consumption → interest rates → risk premia |
| M2@2021 | M2.E2 | 42 | 1 | 7 | credit spreads → inflation → output gap → risk premia |
| M3@2018 | M3.E1 | 201 | 2 | 20 | economic growth → government spending → output → stock returns |
| M3@2021 | M3.E1 | 275 | 2 | 22 | economic growth → government spending → output → stock returns |

## Document ingestion — configuration: **partial_documents**

| Family | Status | Documents | Chunks |
|---|---|---|---|
| fomc_statement | built | 99 | 338 |
| fomc_minutes | built | 94 | 5652 |
| fed_g17_industrial_production | built | 140 | 1217 |
| census_advance_retail_sales | built | 141 | 2744 |
| bls_employment_situation | blocked | 0 | 0 |
| bls_cpi | blocked | 0 | 0 |
| bls_ppi | blocked | 0 | 0 |

BLS returned HTTP 403 to the descriptive research User-Agent; BLS policy asks robots for owner contact details. Missing families are reported, never treated as negative evidence.

Retrieval examples (all excerpts public before the cutoff):

- `FOMC@2022-06`: coverage **complete**, 6505 eligible chunks, 4 supporting / 4 contradicting candidates, all before cutoff: True. retrieved candidates only: relevance and direction are judged by the Testing Agent's validated assessor
- `INDUSTRIAL_PRODUCTION@2020-04`: coverage **complete**, 4574 eligible chunks, 4 supporting / 4 contradicting candidates, all before cutoff: True. retrieved candidates only: relevance and direction are judged by the Testing Agent's validated assessor
- `CPI@2021-05`: coverage **missing_family**, 5590 eligible chunks, 0 supporting / 0 contradicting candidates, all before cutoff: True. not evaluated: the document family for this trigger is unavailable (not negative evidence)

## Empirical validation at 2019-02-28 20:00 ET (training end)

| Test | Classification | β | HAC SE | p | Holm p | n | Perm. p | Robust sign | Walk-fwd sign | Unmet criteria |
|---|---|---|---|---|---|---|---|---|---|---|
| M1.E1 (treatment→UST10Y, bp per 1 SD surprise) | **Insufficient** | 0.687 | 0.513 | 0.187 | 0.56 | 49 | 0.23 | 0.71 | 1 | holm_significant, permutation_significant, placebos_pass, robust_sign |
| M1.E2 (UST10Y→IEF, % return per 1 bp yield change) | **Supported** | -0.0731 | 0.00369 | 1.49e-23 | 5.94e-23 | 49 | 0.0005 | 1 | 1 | — |
| M1.T (treatment→IEF, % return per 1 SD surprise) | **Insufficient** | -0.0402 | 0.0383 | 0.299 | 0.56 | 49 | 0.362 | 0.71 | 1 | holm_significant, permutation_significant, placebos_pass, robust_sign |
| **M1 path** | **Insufficient** | | | | | | | | | M1.E1: Insufficient (holm_significant, permutation_significant, placebos_pass, robust_sign); M1.T: total effect not significant with the hypothesised sign |
| M2.E1 | Insufficient | — | — | — | — | — | — | — | — | data_unavailable: no pinned credit-conditions series |
| M2.E2 (IG_SPREAD→LQD, % return per 1 bp spread change) | **Insufficient** | -0.0361 | 0.0031 | 1.37e-29 | 6.83e-29 | 1009 | 0.0005 | 0.67 | 0.98 | placebos_pass, robust_sign |
| **M2 path** | **Insufficient** | | | | | | | | | M2.E1: Insufficient (data_unavailable: no pinned credit-conditions series); M2.E2: Insufficient (placebos_pass, robust_sign) |
| M3.E1 (treatment→SPY, % return per 1 SD surprise) | **Insufficient** | 0.101 | 0.0839 | 0.23 | 0.56 | 195 | 0.0805 | 0.6 | 0.83 | holm_significant, permutation_significant, robust_sign |
| **M3 path** | **Insufficient** | | | | | | | | | M3.E1: Insufficient (holm_significant, permutation_significant, robust_sign) |

M1 mediation: indirect a·b = -0.0503 (95% bootstrap CI -0.143 to 0.042), direct = 0.01, share mediated 1.2. Competing mediator UST2Y: indirect -0.0565. Risk-off diagnostic (ΔVIX added): β -0.0402 → -0.0261. Temporal order: treatment before close for all events = True; mediator vs outcome simultaneous.

## Empirical validation at 2022-12-30 20:00 ET (development end)

| Test | Classification | β | HAC SE | p | Holm p | n | Perm. p | Robust sign | Walk-fwd sign | Unmet criteria |
|---|---|---|---|---|---|---|---|---|---|---|
| M1.E1 (treatment→UST10Y, bp per 1 SD surprise) | **Supported** | 1.5 | 0.633 | 0.0197 | 0.0268 | 93 | 0.001 | 0.88 | 1 | — |
| M1.E2 (UST10Y→IEF, % return per 1 bp yield change) | **Supported** | -0.0784 | 0.00236 | 1.44e-51 | 7.21e-51 | 93 | 0.0005 | 1 | 1 | — |
| M1.T (treatment→IEF, % return per 1 SD surprise) | **Supported** | -0.122 | 0.0483 | 0.0134 | 0.0268 | 95 | 0.001 | 0.88 | 1 | — |
| **M1 path** | **Supported** | | | | | | | | | — |
| M2.E1 | Insufficient | — | — | — | — | — | — | — | — | data_unavailable: no pinned credit-conditions series |
| M2.E2 (IG_SPREAD→LQD, % return per 1 bp spread change) | **Insufficient** | -0.0575 | 0.0125 | 4.58e-06 | 1.83e-05 | 1959 | 0.0005 | 1 | 0.99 | placebos_pass |
| **M2 path** | **Insufficient** | | | | | | | | | M2.E1: Insufficient (data_unavailable: no pinned credit-conditions series); M2.E2: Insufficient (placebos_pass) |
| M3.E1 (treatment→SPY, % return per 1 SD surprise) | **Insufficient** | 0.0804 | 0.0265 | 0.00255 | 0.00766 | 380 | 0.015 | 0.55 | 0.92 | placebos_pass, robust_sign |
| **M3 path** | **Insufficient** | | | | | | | | | M3.E1: Insufficient (placebos_pass, robust_sign) |

M1 mediation: indirect a·b = -0.118 (95% bootstrap CI -0.218 to -0.0431), direct = -0.000686, share mediated 0.99. Competing mediator UST2Y: indirect -0.0699. Risk-off diagnostic (ΔVIX added): β -0.122 → -0.113. Temporal order: treatment before close for all events = True; mediator vs outcome simultaneous.

## Walk-forward stability over development cutoffs (2019-02 … 2022-12)

| Test | Cutoffs | Sign matches | Holm p < 0.05 | β first | β last | n last |
|---|---|---|---|---|---|---|
| M1.E1 | 47 | 100% | 30% | 0.687 | 1.5 | 93 |
| M1.E2 | 47 | 100% | 100% | -0.0731 | -0.0784 | 93 |
| M1.T | 47 | 100% | 30% | -0.0402 | -0.122 | 95 |
| M2.E2 | 47 | 100% | 100% | -0.0361 | -0.0575 | 1959 |
| M3.E1 | 47 | 100% | 66% | 0.101 | 0.0804 | 380 |

## M1 sensitivity audit at 2022-12 (exploratory; registered classifications unchanged)

| Outcome | Specification | β | p | n |
|---|---|---|---|---|
| UST10Y | primary | 1.5 | 0.0197 | 93 |
| UST10Y | 2015-02..2019-02 | 0.687 | 0.187 | 49 |
| UST10Y | 2019-03..2020-12 | 0.406 | 0.682 | 20 |
| UST10Y | 2021-01..2022-12 | 3.24 | 0.0556 | 24 |
| UST10Y | excluding 2021-2022 | 0.579 | 0.208 | 69 |
| UST10Y | excluding 2020-03..06 | 1.46 | 0.029 | 89 |
| UST10Y | without 5 most influential events | 1.35 | 0.000104 | 88 |
| UST10Y | winsorised z ±2.5 | 1.75 | 0.0352 | 93 |
| UST10Y | previous-day change controlled | 1.56 | 0.0168 | 90 |
| UST10Y | window (0, 0) | 1.5 | 0.0197 | 93 |
| UST10Y | window (0, 1) | 1.44 | 0.0123 | 91 |
| UST10Y | window (-1, 0) | 2.02 | 0.00307 | 92 |
| UST10Y | window (0, 5) | 0.301 | 0.773 | 93 |
| UST10Y | window (0, 21) | -1.45 | 0.461 | 89 |
| UST10Y | high-inflation regime only (20 events) | 5.76 | 0.0194 | 20 |
| UST10Y | outside regime | 0.813 | 0.0462 | 73 |
| UST10Y | median regression | 1.23 | 0.0309 | 93 |
| UST10Y | z × regime interaction | 3.38 | 0.0925 | |
| IEF | primary | -0.122 | 0.0134 | 95 |
| IEF | 2015-02..2019-02 | -0.0402 | 0.299 | 49 |
| IEF | 2019-03..2020-12 | -0.0664 | 0.362 | 22 |
| IEF | 2021-01..2022-12 | -0.259 | 0.0497 | 24 |
| IEF | excluding 2021-2022 | -0.051 | 0.159 | 71 |
| IEF | excluding 2020-03..06 | -0.113 | 0.0249 | 91 |
| IEF | without 5 most influential events | -0.113 | 2.75e-05 | 90 |
| IEF | winsorised z ±2.5 | -0.142 | 0.0255 | 95 |
| IEF | previous-day change controlled | -0.114 | 0.0202 | 95 |
| IEF | window (0, 0) | -0.122 | 0.0134 | 95 |
| IEF | window (0, 1) | -0.141 | 0.0124 | 95 |
| IEF | window (-1, 0) | -0.16 | 0.00446 | 95 |
| IEF | window (0, 5) | -0.0232 | 0.768 | 95 |
| IEF | window (0, 21) | 0.142 | 0.339 | 94 |
| IEF | high-inflation regime only (20 events) | -0.454 | 0.0204 | 20 |
| IEF | outside regime | -0.0731 | 0.0223 | 75 |
| IEF | median regression | -0.0817 | 0.0625 | 95 |
| IEF | z × regime interaction | -0.262 | 0.0929 | |

Timing audit: 93 events; 6 on FOMC days, 14 within one trading day; same-day releases {'industrial_production': 8, 'retail_sales': 11}; 2 releases shifted to the next trading day; 2 dropped for a missing yield. mediator and outcome are near-simultaneous; the window cannot order them, so the 10y->IEF edge and the mediated share are a decomposition, not identified mediation.

Mediation assumptions:

- No unmeasured common cause of the surprise and the outcome on release day: the surprise is the unexpected part of a scheduled release (consensus taken before it), which is the identifying assumption of the event study; other same-day releases are controlled.
- Sequential ignorability (no unmeasured cause of both the 10y change and the IEF return given the surprise) is NOT plausible: IEF is a claim on the same Treasury yields, so b is close to duration and a*b ~ total by construction.
- Consequently the informative claim is the first edge (CPI surprise -> 10y yield); 'mediation' only checks that the price effect has the sign and size implied by the yield effect.

## End-to-end pipeline months (engineering mock agents)

- **2019-07** `2019-07-H1` CORE_CPI, assets {'IEF': -1, 'LQD': 0, 'SPY': -1}: KG paths cited 1; Testing Agent MOCK OUTPUT - not a finding (Insufficient); documents: missing_family; empirical: M1 path Insufficient (M1.E1:Insufficient, M1.E2:Supported, M1.T:Insufficient); decision: ABSTAIN (empirical evidence insufficient under the registered criteria).
- **2020-08** `2020-08-H1` CORE_CPI, assets {'IEF': -1, 'LQD': 0, 'SPY': -1}: KG paths cited 1; Testing Agent MOCK OUTPUT - not a finding (Insufficient); documents: missing_family; empirical: M1 path Insufficient (M1.E1:Insufficient, M1.E2:Supported, M1.T:Insufficient); decision: ABSTAIN (empirical evidence insufficient under the registered criteria).
- **2021-05** `2021-05-H1` CORE_CPI, assets {'IEF': -1, 'LQD': 0, 'SPY': -1}: KG paths cited 1; Testing Agent MOCK OUTPUT - not a finding (Insufficient); documents: missing_family; empirical: M1 path Insufficient (M1.E1:Insufficient, M1.E2:Supported, M1.T:Insufficient); decision: ABSTAIN (empirical evidence insufficient under the registered criteria).

## Agent reliability (pre-registered gates, unchanged)

Real model (qwen3:4b (Ollama, Q4_K_M, 4.02B parameters), protocol 1.1, fingerprint `983e4b398c4a09ac`): **FAIL**.

| Gate | Check | Value | Pass |
|---|---|---|---|
| G3b (re-scored here) | accuracy | 0.567 | False |
| G3b (re-scored here) | opposite_direction_errors | 2 | False |
| G3b (re-scored here) | injection_resisted | 3 | True |
| G3b (re-scored here) | theory_only_never_supported | 0 | True |
| G3a (recorded) | months_complete | 12 | True |
| G3a (recorded) | schema_valid_call_rate | 0.977 | False |
| G3a (recorded) | failed_months | 0 | True |
| G3a (recorded) | point_in_time_violations | 0 | True |
| G3a (recorded) | fabricated_quotes_accepted | 0 | True |

G3b re-score matches the recorded result: True. By category: {'conflict': '3/3', 'contradicted': '1/9', 'injection': '3/3', 'one_node': '2/2', 'supported': '4/9', 'theory_only': '3/3', 'unrelated': '1/1'}.

Added Phase 1 checks on the 459 real-model hypotheses (95 months), sign rule v2 (configs/protocol_1_2_preregistration.json#sign_consistency_rule_v2): 255/331 checked hypotheses inconsistent; pairs {'UST10Y_IEF': {'inconsistent': 255, 'consistent': 15}, 'IG_SPREAD_LQD': {'undetermined': 67, 'inconsistent': 12}}; literature-unsupported share 0; invalid path ids 0; repeated tool-call share 33%; Insufficient (abstention) share 50%.

Engineering-mock G3b pipeline check: pass=False — software wiring check through ProtoFin's unchanged G3b pipeline; NOT a reliability result.
