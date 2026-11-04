# Methodology

## Time protocol

| Window | Months | Use |
|---|---|---|
| Training / burn-in | 2015-02 … 2019-02 | Estimation |
| Development | 2019-03 … 2022-12 | Implementation, testing, the demonstration |
| Protected test | 2023-01 … 2026-08 | **Sealed.** Every loader truncates before 2023-01-01, and every guard raises `SealedWindowError` |

- **Decision cutoff:** 20:00 America/New_York on the month's last common SPY/IEF/LQD trading day.
- **Horizon:** one month, used as the long robustness window `[0, 21]`.
- **Graph vintage:** the decision year minus 1.
- **Documents:** eligible only if `available_at < T`, using the release time printed in the document.

## Observables

| Concept (KG nodes, `configs/mechanisms_v1.json`) | Series | Unit | Available at |
|---|---|---|---|
| CPI surprise (`inflation`, `inflation surprises`, …) | Bloomberg CPI MoM `ACTUAL_RELEASE − BN_SURVEY_MEDIAN`, standardised by the prior 12 releases | SD | release date 08:30 ET |
| Growth surprise (`economic growth`, `output growth`, …) | NFP, advance retail sales, industrial production, ISM manufacturing, same rule | SD | 08:30, 09:15 or 10:00 ET |
| Treasury yields | FRED DGS10, first-published value | bp | next federal business day 18:00 ET, or the first ALFRED vintage |
| Credit spreads | FRED BAA10Y, **proxy**: Moody's Baa minus 10y Treasury, not an IG OAS | bp | same |
| Credit conditions | none pinned: **untested** | — | — |
| IEF / LQD / SPY | Distribution-adjusted close, ProtoFin splice | % log return | close day 16:00 ET |

## Edge tests

For an edge from a release surprise, day 0 is the first trading day on or after the release. The window `[a, b]` runs from the close of day a−1 to the close of day b. The primary regression is

`Δoutcome[0,0] = α + β · z + γ′ · (other same-day surprises) + ε`

with Newey–West HAC errors. The lag count is `max(floor(4(n/100)^(2/9)), ceil(window / median event spacing))`, which covers overlapping long windows.

Edges between two market variables are tested in two ways:
- on release days, controlling for z (M1.E2);
- on all trading days, controlling for the 10y yield change so the spread coefficient is not the duration effect (M2.E2).

| Check | Definition |
|---|---|
| Placebo, pre-event | Same regression on windows `[−1,−1]` and `[−5,−1]`, before the news was public. A significant effect means anticipation, leakage or a timing error |
| Placebo, lead | Today's outcome on tomorrow's mediator change (market-variable edges) |
| Permutation | 2,000 draws on residualised x (Frisch–Waugh), seed 20261104 |
| Robustness | Windows `[0,1]`, `[0,5]`, `[0,21]`; no controls; FOMC-day exclusion; alternative treatments (core CPI; single growth indicators); training vs development subperiods; all-days sample |
| Walk-forward stability | Primary estimate at every earlier monthly cutoff with n ≥ 36, using only events complete by that cutoff |
| Multiple testing | Holm across all testable primary edge and total-effect tests at the cutoff (5 tests); BH q reported |

A row enters an estimate at cutoff T only if its `complete_at` ≤ T. `complete_at` is the latest `available_at` over the treatment and every window endpoint. The leakage tests overwrite every value after T, then require bit-identical estimates and classifications. They do this on synthetic data and on the real data.

## Classification (`configs/validation_criteria_v1.json`, registered before estimation)

| Class | Edge rule |
|---|---|
| **Supported** | n ≥ 36 · sign = hypothesis · Holm p < 0.05 · permutation p < 0.05 · every placebo p ≥ 0.10 · robustness sign share ≥ 0.75 · walk-forward sign share ≥ 0.75 over ≥ 12 cutoffs |
| **Contradicted** | n ≥ 36 · placebos pass · and either (opposite sign with Holm p < 0.05 and permutation p < 0.05) or the 90% CI lies inside ± the minimum material effect |
| **Insufficient** | Everything else, including unavailable data, which is never treated as contradiction |

| Class | Path rule |
|---|---|
| **Supported** | Every edge Supported · total effect correctly signed with Holm p < 0.05 · 95% bootstrap CI of the indirect effect a·b excludes 0 with the right sign · treatment timestamps precede every outcome |
| **Contradicted** | Any edge Contradicted, or a significant total effect with the opposite sign |
| **Insufficient** | Otherwise |

Each path also reports two competing explanations:
- a rival mediator (2y yield, the policy-expectations channel);
- a risk-off diagnostic (ΔVIX added). ΔVIX is a post-treatment variable, so it is a diagnostic, not an identifying control.

Mediator and outcome are both measured at the close, so the mediation is a decomposition consistent with the path, not proof of it.

**None of these classes establishes causation.** Significance, mediation and a valid citation are evidence about historical associations under stated criteria. Out-of-sample predictive validation is a separate Phase 2 question.

## Abstention

`pipeline/historical.py::assess`:

| Condition | Outcome |
|---|---|
| No registered test, or empirical classification Insufficient | Abstain |
| Hypothesis signs internally inconsistent (yield up with IEF up) | Abstain |
| Testing Agent (real model) disagrees with the empirical classification | Abstain, confidence Low |
| Otherwise | Report, confidence at most Medium. Phase 1 never says High, because causal identification is absent |
| Mock agent output | Excluded from the decision and labelled |
