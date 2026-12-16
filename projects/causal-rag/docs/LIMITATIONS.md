# Limitations and open items

## Findings are not causal claims

- **Supported means a historical association under registered criteria. It does not mean a causal edge.**
  - The release-day event study removes much confounding: the surprise is news, and same-day surprises are controlled.
  - It cannot exclude every coincident shock.
  - Mediator and outcome are measured simultaneously, so mediation is not identified by timing.
- **M1 (CPI → 10y → IEF) is Supported only at the final development cutoff.**
  - It is Insufficient at the end of training: β = 0.69 bp/SD, p = 0.19.
  - Its first edge is Holm-significant at only 30% of the development cutoffs.
  - The development-subperiod estimate (2.07 bp/SD) is three times the training one, consistent with the 2021–22 inflation regime.
  - Treat it as regime-dependent until Phase 2 out-of-sample work.
  - **Sensitivity audit at 2022-12** (exploratory, `outputs/validation/sensitivity_M1_2022-12.json`):

    | Check | β (bp/SD) | p |
    |---|---|---|
    | Excluding 2021–22 | 0.58 | 0.21 (not significant) |
    | 2021–22 only | 3.24 | 0.056 |
    | Dropping 2022 alone (leave-one-year-out) | 0.83 | 0.03 |
    | Ex-ante high-inflation regime (20 events) | 5.76 | 0.02 |
    | Outside that regime | 0.81 | 0.046 |
    | Without the 5 most influential events | 1.35 | < 0.001 |
    | Median regression | 1.23 | 0.03 |
    | Previous-day yield change controlled | 1.56 | 0.017 |

    - The z × regime interaction is 3.38 (p = 0.09).
    - The edge holds on outliers and the pre-trend control, but its size and significance come mostly from 2021–22.
  - **The 1M horizon is not supported:** windows [0, 5] and [0, 21] are not significant, and the [0, 21] IEF sign reverses. The effect is a release-day effect.
  - **Timing:**
    - 6 of 93 CPI releases fall on FOMC statement days, and 14 within one trading day. The registered FOMC-exclusion robustness keeps the sign.
    - Retail sales (11) and industrial production (8) are sometimes released the same day and are controlled.
    - The H.15 10y yield (indicative quotes around 15:30 ET) and the IEF close (16:00) are near-simultaneous.
  - **Mediation:**
    - Sequential ignorability is not plausible: IEF is a claim on the same Treasury yields, so a·b ≈ total by construction.
    - The informative claim is the first edge (CPI surprise → 10y yield).
- **M1.E2 (yield → IEF) is close to a duration identity.** Its support says nothing about the macro trigger.
- **M2.E2 (spread → LQD) fails its lead placebo.** Tomorrow's BAA10Y change explains today's LQD return (p = 0.002), which suggests timing or staleness in the Moody's-based proxy. It stays Insufficient.
- **M3 (growth → SPY) is Insufficient.**
  - The sign is unstable across windows and indicators: positive for NFP (0.13%/SD), near zero or negative for ISM (−0.07) and retail sales (−0.01).
  - The pre-event placebo is borderline (p = 0.084).
  - This is consistent with the known state dependence ("good news is bad news").

## Data

| Item | Status |
|---|---|
| Credit-conditions series | **Missing.** M2.E1 is untested; it would need e.g. SLOOS or the NFCI credit subindex, pinned with vintages and documented as a new input |
| IG credit spread | BAA10Y **proxy**, approved by the ProtoFin lead 2026-10-28; not an IG OAS |
| FF_FUTURES_6M | **Missing.** The workbook policy series is not equivalent (see REPRODUCIBILITY.md) |
| Release times | Agency standard schedules; the workbook stores dates only. All are before the 16:00 close and the 20:00 cutoff |
| ISM release dates | No independent ALFRED check, because ISM is not on ALFRED |
| Treasury/spread revisions | First-published values. ALFRED-aware availability is from ProtoFin |

## Documents (gap B)

- Fed (statements, minutes, G.17) and Census advance retail sales are built: 474 documents, 9,954 chunks, PIT audit passes.
- **BLS is blocked.** The Employment Situation, CPI and PPI index pages returned HTTP 403 to ProtoFin's descriptive User-Agent, from the cloud (2026-10-29) and from this network (2026-11-04).
  - BLS policy asks robots to identify a contact.
  - Legitimate routes investigated on 2026-11-04 (no access restriction was bypassed):

    | Route | Status |
    |---|---|
    | BLS with a contact (BLS's own requirement) | Implemented: `causal-rag corpus fetch --bls-contact <team e-mail or URL>`. Same URLs, spacing and single attempt as ProtoFin's fetcher; only the contact is appended to the User-Agent, and it is redacted from logs. **Not run:** it needs a contact the team chooses |
    | FRASER (St. Louis Fed archive of BLS releases) | API returns 401 without a key (free registration by a person); HTML pages sit behind bot protection and time out for scripted clients. Would need an API key and a recorded source deviation |
    | Browser capture | ProtoFin's `scripts/browser/ap3_corpus_capture.js` plus `ap3_corpus_import --zips`, run by a person in a browser. Same hash and date checks |

  - Whichever route is used, publication times come from the release line printed in each document and are cross-checked against ALFRED vintage dates (ProtoFin builder).
- The run configuration is therefore **Reduced Evidence** for the agents and **partial documents** for retrieval.
  - CPI, PPI and NFP hypotheses report `coverage: missing_family`, never negative evidence.

## Agent reliability (gap C)

- **No passing real-model evaluation exists.** The latest genuine run (qwen3:4b, protocol 1.1) fails:
  - G3b: accuracy 0.567 < 0.80; 2 opposite-direction errors > 1.
  - G3a: schema-valid call rate 0.977 < 0.98.
  - Thresholds are unchanged.
- **The software is not the limiting factor.** ProtoFin's oracle regression scores G3b 30/30 through the same pipeline, and it passes here.
- **New finding: 318 of 349 (91%) checkable real-model hypotheses have internally inconsistent signs** (e.g. 10y yield up and IEF up).
  - This is a model reasoning failure, possibly aggravated by the prompt's "7-10 year US Treasury prices (IEF)" / "+1 (up)" wording.
  - The prompt is preregistered and was not changed. The pipeline now abstains on such hypotheses.
  - A protocol 1.2 proposal should add an explicit price-versus-yield instruction, registered before any rerun.
- **No new real-model run was made.**
  - ProtoFin's budget record sets $0 for paid inference.
  - No local model server was available on this machine.
  - All agent output in the demonstration is the engineering mock, labelled as such.

## Scope

- No allocation, forecasting or portfolio evaluation (Phase 2).
- No protected-window access.
