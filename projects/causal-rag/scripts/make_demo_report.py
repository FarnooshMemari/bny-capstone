#!/usr/bin/env python3
"""Render docs/DEMO_REPORT.md from outputs/demo/demo_report.json (every number comes from the run record)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def f(x, d=3):
    return "—" if x is None else (f"{x:.{d}g}" if isinstance(x, float) else str(x))


def main() -> int:
    r = json.loads((ROOT / "outputs/demo/demo_report.json").read_text())
    C = r["components"]
    L = [f"# Phase 1 development demonstration", "",
         f"Generated {r['generated_utc'][:19]} UTC by `causal-rag demo` (agent provider: `{r['agent_provider']}`). "
         "Development and training data only; the protected window 2023-01..2026-08 was never opened.", "",
         "> Agent outputs below come from the deterministic **engineering mock** and are wiring checks, **not findings**. "
         "Empirical classifications are computed from real historical data. None of them establishes causation.", "",
         "## Components executed", "", "| Component | Executed | Seconds |", "|---|---|---|"]
    for k, v in C.items():
        L.append(f"| {k} | {'yes' if v['executed'] else 'NO: ' + v.get('error', '')} | {v.get('seconds', '')} |")
    pins = C["upstream_pins"]["result"]
    L += ["", "## Provenance and data checks", "",
          f"- ProtoFin `{pins['protofin_commit'][:7]}` checked out clean; CauseTrace `{pins['causetrace_commit'][:7]}` verified blob-for-blob ({pins['causetrace_files_verified']} files).",
          "- Pinned inputs re-hashed: " + "; ".join(f"`{Path(k).name}` {v['ok']} OK / {v['mismatch']} mismatch" for k, v in C["pinned_inputs_hash_check"]["result"].items()) + "."]
    be = C["bloomberg_events"]["result"]
    pc = be["panel_check"]
    L.append(f"- Bloomberg workbook SHA-256 `{be['workbook_sha256'][:12]}…` matches the pin. Event table reproduces ProtoFin's canonical panel: "
             f"{pc['cells_compared']} cells, max |diff| {pc['max_abs_diff']:.1e}, {pc['missingness_mismatches']} missingness mismatches.")
    al = be["alfred_release_date_check"]
    L.append("- Release dates vs ALFRED vintages: " + ", ".join(f"{k} {v['n'] - len(v['not_in_alfred'])}/{v['n']}" if v["checked"] else f"{k} unchecked"
                                                       for k, v in al.items()) + ".")
    L += ["", "## Knowledge-graph confirmation (CauseTrace vintages)", "", "| Mechanism @ vintage | Edge | Paths | Direct | Max papers | Example path |", "|---|---|---|---|---|---|"]
    for k, v in C["kg_mechanism_confirmation"]["result"].items():
        for e, ev in v["edges"].items():
            ex = " → ".join(ev["example_paths"][0]) if ev["example_paths"] else "—"
            L.append(f"| {k} | {e} | {ev['n_paths']} | {ev['n_direct']} | {ev['max_distinct_papers']} | {ex} |")
    di = C["document_ingestion"]["result"]
    L += ["", f"## Document ingestion — configuration: **{di['configuration']}**", "", "| Family | Status | Documents | Chunks |", "|---|---|---|---|"]
    for k, v in di["families"].items():
        L.append(f"| {k} | {v['status']} | {v['documents_fetched']} | {v['chunks']} |")
    L += ["", di["note"], "", "Retrieval examples (all excerpts public before the cutoff):", ""]
    for k, v in C["document_retrieval_examples"]["result"].items():
        L.append(f"- `{k}`: coverage **{v['coverage']}**, {v['eligible_chunks']} eligible chunks, {len(v['supporting'])} supporting / "
                 f"{len(v['contradicting'])} contradicting candidates, all before cutoff: {v['all_before_cutoff']}. {v['evidence_status']}")
    for lab in ("empirical_validation_training_end", "empirical_validation_development_end"):
        v = C[lab]["result"]
        L += ["", f"## Empirical validation at {v['cutoff'][:16]} ET ({lab.split('_', 2)[2].replace('_', ' ')})", "",
              "| Test | Classification | β | HAC SE | p | Holm p | n | Perm. p | Robust sign | Walk-fwd sign | Unmet criteria |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for m, M in v["mechanisms"].items():
            for k, t in M["tests"].items():
                p = t.get("primary")
                if not p:
                    L.append(f"| {k} | {t.get('classification')} | — | — | — | — | — | — | — | — | {t.get('reason')} |")
                    continue
                L.append(f"| {k} ({t['from']}→{t['to']}, {t['unit']}) | **{t['classification']}** | {f(p['beta'])} | {f(p['se'])} | {f(p['p'])} | {f(t.get('p_holm'))} | {p['n']} | "
                         f"{f(t.get('permutation_p'))} | {f(t.get('robustness_sign_share'), 2)} | {f(t.get('walkforward_sign_share'), 2)} | {', '.join(t.get('reasons') or []) or '—'} |")
            L.append(f"| **{m} path** | **{M['path_classification']}** | | | | | | | | | {'; '.join(M['path_reasons']) or '—'} |")
        med = v["mechanisms"]["M1"].get("path_diagnostics", {})
        if med.get("mediation"):
            md = med["mediation"]
            L.append("")
            L.append(f"M1 mediation: indirect a·b = {f(md['indirect'])} (95% bootstrap CI {f(md['ci95'][0])} to {f(md['ci95'][1])}), direct = {f(md['direct'])}, "
                     f"share mediated {f(md['share_mediated'], 2)}. Competing mediator UST2Y: indirect {f(med.get('competing_mediator_UST2Y', {}).get('indirect'))}. "
                     f"Risk-off diagnostic (ΔVIX added): β {f(med.get('competing_riskoff_vix_control', {}).get('beta_without_vix'))} → {f(med.get('competing_riskoff_vix_control', {}).get('beta_with_vix'))}. "
                     f"Temporal order: treatment before close for all events = {med.get('temporal_order', {}).get('treatment_before_close_all_events')}; mediator vs outcome simultaneous.")
    L += ["", "## Walk-forward stability over development cutoffs (2019-02 … 2022-12)", "", "| Test | Cutoffs | Sign matches | Holm p < 0.05 | β first | β last | n last |", "|---|---|---|---|---|---|---|"]
    for k, v in C["walkforward_development"]["result"].items():
        L.append(f"| {k} | {v['cutoffs']} | {v['sign_match_share']:.0%} | {v['holm_p_lt_0.05_share']:.0%} | {f(v['beta_first'])} | {f(v['beta_last'])} | {v['n_last']} |")
    sens = C.get("sensitivity_M1_development_end", {}).get("result")
    if sens:
        L += ["", "## M1 sensitivity audit at 2022-12 (exploratory; registered classifications unchanged)", "",
              "| Outcome | Specification | β | p | n |", "|---|---|---|---|---|"]
        for y, o in sens["outcomes"].items():
            rows = [("primary", o["primary"])] + [(k, v) for k, v in o["subperiods"].items()] + \
                   [("without 5 most influential events", o["influence"]["without_top5"]), ("winsorised z ±2.5", o["winsorised_z_2.5"]),
                    ("previous-day change controlled", o["pre_trend_control"])] + [(f"window {k}", v) for k, v in o["windows"].items()]
            g = o.get("inflation_regime")
            if g:
                rows += [(f"high-inflation regime only ({g['events_in_regime']} events)", g["beta_in_regime_only"]),
                         ("outside regime", g["beta_outside_regime_only"])]
            for name, v in rows:
                L.append(f"| {y} | {name} | {f(v['beta']) if v else '—'} | {f(v['p']) if v else '—'} | {v['n'] if v else '—'} |")
            L.append(f"| {y} | median regression | {f(o['median_regression']['beta'])} | {f(o['median_regression']['p'])} | {o['median_regression']['n']} |")
            if g:
                L.append(f"| {y} | z × regime interaction | {f(g['interaction'])} | {f(g['interaction_p'])} | |")
        ta = sens["timing_audit"]
        L += ["", f"Timing audit: {ta['events']} events; {ta['fomc_same_day']} on FOMC days, {ta['fomc_within_1_trading_day']} within one trading day; "
                  f"same-day releases {ta['same_day_other_releases']}; {ta['release_shifted_to_next_trading_day']} releases shifted to the next trading day; "
                  f"{ta['events_dropped_missing_yield']} dropped for a missing yield. {ta['implication']}.", "",
              "Mediation assumptions:", ""] + [f"- {x}" for x in sens["mediation_assumptions"]]
    L += ["", "## End-to-end pipeline months (engineering mock agents)", ""]
    for m in r["demo_months"]:
        p = C[f"pipeline_{m}"]["result"]
        for h in p["hypotheses"]:
            emp = "; ".join(f"{e[0]} path {e[1]} ({', '.join(f'{a}:{b}' for a, b in e[2].items())})" for e in h["empirical"]) or "no registered test"
            L.append(f"- **{m}** `{h['id']}` {h['trigger']}, assets {h['predicted_assets']}: KG paths cited {h['kg_paths_cited']}; Testing Agent {h['testing_agent']}; "
                     f"documents: {h['documents']}; empirical: {emp}; decision: {'ABSTAIN' if h['assessment']['abstain'] else 'report'} ({'; '.join(h['assessment']['reasons'])}).")
    rel = C["reliability"]["result"]
    rm = rel["real_model"]
    L += ["", "## Agent reliability (pre-registered gates, unchanged)", "",
          f"Real model ({rm['source']['model']}, protocol {rm['source']['protocol']['version']}, fingerprint `{rm['source']['protocol']['fingerprint']}`): **{rm['verdict']}**.", "",
          "| Gate | Check | Value | Pass |", "|---|---|---|---|"]
    for k, v in rm["G3b_rescored"]["checks"].items():
        L.append(f"| G3b (re-scored here) | {k} | {f(v['value'])} | {v['pass']} |")
    for k, v in rm["G3a_recorded"]["checks"].items():
        L.append(f"| G3a (recorded) | {k} | {f(v['value'])} | {v['pass']} |")
    pq = rm["phase1_checks"]
    sc = pq["sign_consistency"]
    L += ["", f"G3b re-score matches the recorded result: {rm['G3b_rescored']['matches_recorded']}. By category: {rm['G3b_rescored']['by_category']}.", "",
          f"Added Phase 1 checks on the {pq['hypotheses']} real-model hypotheses ({pq['months']} months), sign rule {sc['rule']}: "
          f"{sc['hypotheses_with_any_inconsistency']}/{sc['hypotheses_checked']} checked hypotheses inconsistent; pairs {sc['pairs']}; "
          f"literature-unsupported share {f(pq['literature_unsupported_share'])}; invalid path ids {pq['invalid_path_ids_dropped']}; "
          f"repeated tool-call share {pq['repeated_tool_call_share']:.0%}; Insufficient (abstention) share {pq['abstention_share']:.0%}.", "",
          f"Engineering-mock G3b pipeline check: pass={rel['engineering_mock_pipeline_check']['pass']} — {rel['engineering_mock_pipeline_check']['meaning']}."]
    (ROOT / "docs/DEMO_REPORT.md").write_text("\n".join(L) + "\n")
    print("wrote docs/DEMO_REPORT.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
