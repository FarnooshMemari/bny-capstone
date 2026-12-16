"""Exploratory sensitivity and design audit for a mechanism (M1 by default). Never changes a registered classification.

Everything here uses only events complete by the cutoff (same samples as the registered tests):
- subperiods, leave-one-year-out, excluding 2021-22 and the 2020 stress months;
- influence (largest |DFBETA| events removed), median (LAD) regression, winsorised surprises;
- an ex-ante inflation regime: trailing mean of the previous 12 headline-CPI MoM prints > 0.25 %/month (about 3 %
  a year, i.e. 1 pp above the Fed's target), chosen before looking at estimates; z x regime interaction;
- alternative windows, including the contaminated [-1, 0];
- timing audit: FOMC proximity, same-day releases, shifted events, missing yields;
- a pre-trend control (the previous day's yield change).
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd
import statsmodels.api as sm

from causal_rag import audit
from causal_rag.data.pit import to_cutoff
from causal_rag.validation import stats as st
from causal_rag.validation.events import EventData, control_columns

REGIME_THRESHOLD_MOM = 0.25
STRESS_2020 = ("2020-03-01", "2020-06-30")


def _fit(df: pd.DataFrame, extra: List[str] | None = None, controls: bool = True) -> dict | None:
    if len(df) < 12:
        return None
    cols = (control_columns(df) if controls else []) + list(extra or [])
    X = df[["x", *cols]].astype(float)
    X = X.loc[:, (X.std(ddof=0) > 0) | (X.columns == "x")]
    f = st.ols_hac(df["y"].to_numpy(float), X, "x", st.hac_lags(len(df)))
    return {k: f[k] for k in ("beta", "se", "p", "n", "ci95")}


def _slice(df: pd.DataFrame, mask) -> pd.DataFrame:
    out = df[mask].copy()
    out.attrs.update(df.attrs)
    return out


def regime_flags(ed: EventData, indicator: str = "cpi") -> pd.Series:
    """True when the mean of the previous 12 releases' actual MoM (known before this release) exceeds the threshold."""
    ev = ed.events[ed.events["indicator"] == indicator].sort_values("release_date")
    prev = ev["actual"].shift(1).rolling(12, min_periods=12).mean()
    return pd.Series((prev > REGIME_THRESHOLD_MOM).to_numpy(), index=pd.DatetimeIndex(ev["release_date"]))


def audit_mechanism(ed: EventData, mech: dict, cutoff, outcome_vars=("UST10Y", "IEF")) -> Dict:
    c = to_cutoff(cutoff)
    inds = mech["treatment"]["indicators"]
    ctrl = mech.get("same_day_controls", [])
    out: Dict = {"cutoff": str(c), "label": mech["label"], "status": "exploratory sensitivity; registered classifications unchanged", "outcomes": {}}
    reg = regime_flags(ed, inds[0]) if "actual" in ed.events.columns else None
    for y in outcome_vars:
        base = ed.event_sample(inds, "treatment", y, (0, 0), ctrl, cutoff=c)
        day = pd.to_datetime(base["event_day"])
        r: Dict = {"primary": _fit(base)}
        r["subperiods"] = {
            "2015-02..2019-02": _fit(_slice(base, day < "2019-03-01")),
            "2019-03..2020-12": _fit(_slice(base, (day >= "2019-03-01") & (day < "2021-01-01"))),
            "2021-01..2022-12": _fit(_slice(base, day >= "2021-01-01")),
            "excluding 2021-2022": _fit(_slice(base, day < "2021-01-01")),
            "excluding 2020-03..06": _fit(_slice(base, ~((day >= STRESS_2020[0]) & (day <= STRESS_2020[1])))),
        }
        r["leave_one_year_out"] = {str(yr): _fit(_slice(base, day.dt.year != yr)) for yr in sorted(day.dt.year.unique())}
        # influence: DFBETA of the slope
        X = sm.add_constant(base[["x", *control_columns(base)]].astype(float))
        X = X.loc[:, X.std(ddof=0) > 0].assign(const=1.0)
        infl = sm.OLS(base["y"].to_numpy(float), X).fit().get_influence()
        dfb = np.abs(infl.dfbetas[:, list(X.columns).index("x")])
        top = np.argsort(-dfb)[:5]
        r["influence"] = {"top5_events": [str(pd.Timestamp(base["event_day"].iloc[i]).date()) for i in top],
                          "without_top5": _fit(_slice(base, ~np.isin(np.arange(len(base)), top)))}
        q = sm.QuantReg(base["y"].to_numpy(float), sm.add_constant(base[["x"]].astype(float))).fit(q=0.5)
        r["median_regression"] = {"beta": float(q.params["x"]), "p": float(q.pvalues["x"]), "n": int(len(base))}
        w = base.copy()
        w["x"] = w["x"].clip(-2.5, 2.5)
        r["winsorised_z_2.5"] = _fit(w)
        if reg is not None:
            g = base.copy()
            g["high_inflation_regime"] = reg.reindex(pd.DatetimeIndex(ed.ev.set_index(["event_day", "indicator"]).loc[list(zip(g["event_day"], g["indicator"])), "release_date"])).to_numpy(bool)
            g["x_x_regime"] = g["x"] * g["high_inflation_regime"]
            fx = _fit(g, ["high_inflation_regime", "x_x_regime"])
            Xg = sm.add_constant(g[["x", "high_inflation_regime", "x_x_regime"] + control_columns(base)].astype(float))
            Xg = Xg.loc[:, Xg.std(ddof=0) > 0].assign(const=1.0)
            fit = sm.OLS(g["y"].to_numpy(float), Xg).fit(cov_type="HAC", cov_kwds={"maxlags": st.hac_lags(len(g))})
            r["inflation_regime"] = {"definition": f"mean of previous 12 CPI MoM prints > {REGIME_THRESHOLD_MOM}% (ex ante)",
                                     "events_in_regime": int(g["high_inflation_regime"].sum()),
                                     "regime_dates": [str(pd.Timestamp(d).date()) for d in g.loc[g["high_inflation_regime"], "event_day"].iloc[[0, -1]]] if g["high_inflation_regime"].any() else None,
                                     "beta_normal": fx["beta"] if fx else None, "interaction": float(fit.params.get("x_x_regime", np.nan)),
                                     "interaction_p": float(fit.pvalues.get("x_x_regime", np.nan)),
                                     "beta_in_regime_only": _fit(_slice(g, g["high_inflation_regime"])),
                                     "beta_outside_regime_only": _fit(_slice(g, ~g["high_inflation_regime"]))}
        r["windows"] = {str(wnd): _fit(ed.event_sample(inds, "treatment", y, wnd, ctrl, cutoff=c)) for wnd in ((0, 0), (0, 1), (-1, 0), (0, 5), (0, 21))}
        pre = ed.event_sample(inds, "treatment", y, (0, 0), ctrl, var_controls=[], cutoff=c)
        lag = ed.event_sample(inds, "treatment", y, (-1, -1), ctrl, cutoff=c)[["event_day", "y"]].rename(columns={"y": "v_pre_day_change"})
        pre = pre.merge(lag, on="event_day", how="inner")
        pre.attrs.update(base.attrs)
        r["pre_trend_control"] = _fit(pre)
        out["outcomes"][y] = r
    # timing audit
    base = ed.event_sample(inds, "treatment", outcome_vars[0], (0, 0), ctrl, cutoff=c)
    pos = ed.td.searchsorted(pd.DatetimeIndex(base["event_day"]))
    fomc = sorted(ed._fomc_pos)
    near = [min((abs(int(p) - f) for f in fomc), default=99) for p in pos]
    evs = ed.ev[ed.ev["indicator"].isin(inds) & (ed.ev["event_day"] <= c.tz_localize(None))]
    out["timing_audit"] = {
        "events": int(len(base)), "events_dropped_missing_yield": base.attrs.get("dropped_missing"),
        "release_shifted_to_next_trading_day": int(evs["shifted_to_next_trading_day"].sum()),
        "fomc_same_day": int(sum(d == 0 for d in near)), "fomc_within_1_trading_day": int(sum(d <= 1 for d in near)),
        "same_day_other_releases": {cc.replace("c_", ""): int((base[cc] != 0).sum()) for cc in control_columns(base)},
        "treatment_time": "08:30 ET (BLS schedule), before both closes",
        "mediator_time": "H.15 10y CMT, based on indicative quotes around 15:30 ET",
        "outcome_time": "IEF close 16:00 ET",
        "implication": "mediator and outcome are near-simultaneous; the window cannot order them, so the 10y->IEF edge and the mediated share are a decomposition, not identified mediation",
    }
    out["mediation_assumptions"] = [
        "No unmeasured common cause of the surprise and the outcome on release day: the surprise is the unexpected part of a scheduled release (consensus taken before it), which is the identifying assumption of the event study; other same-day releases are controlled.",
        "Sequential ignorability (no unmeasured cause of both the 10y change and the IEF return given the surprise) is NOT plausible: IEF is a claim on the same Treasury yields, so b is close to duration and a*b ~ total by construction.",
        "Consequently the informative claim is the first edge (CPI surprise -> 10y yield); 'mediation' only checks that the price effect has the sign and size implied by the yield effect.",
    ]
    audit.log("validation", "sensitivity", "audit", cutoff=str(c), mechanism=mech["label"],
              summary={y: {"primary": r["primary"], "excluding_2021_2022": r["subperiods"]["excluding 2021-2022"],
                           "regime_interaction_p": r.get("inflation_regime", {}).get("interaction_p")} for y, r in out["outcomes"].items()},
              timing=out["timing_audit"])
    return out
