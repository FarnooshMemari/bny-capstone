"""Statistical primitives: OLS with Newey-West HAC errors, permutation and bootstrap tests, multiple-testing control."""
from __future__ import annotations

import math
from typing import Dict, List, Sequence

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats


def hac_lags(n: int, window_len: int = 1, median_spacing: float = 1.0) -> int:
    nw = int(math.floor(4 * (max(n, 1) / 100) ** (2 / 9)))
    overlap = int(math.ceil(window_len / max(median_spacing, 1.0)))
    return max(1, nw, overlap)


def ols_hac(y: np.ndarray, X: pd.DataFrame, focal: str, lags: int, ci_levels=(0.90, 0.95)) -> Dict:
    Xc = sm.add_constant(X, has_constant="add")
    fit = sm.OLS(np.asarray(y, float), Xc).fit(cov_type="HAC", cov_kwds={"maxlags": lags, "use_correction": True})
    b, se = float(fit.params[focal]), float(fit.bse[focal])
    df = max(1, int(fit.df_resid))
    t = b / se if se > 0 else float("nan")
    p = float(2 * stats.t.sf(abs(t), df)) if np.isfinite(t) else float("nan")
    out = {"beta": b, "se": se, "t": t, "p": p, "n": int(fit.nobs), "r2": float(fit.rsquared), "hac_lags": lags,
           "controls": [c for c in X.columns if c != focal]}
    for lvl in ci_levels:
        q = stats.t.ppf(0.5 + lvl / 2, df)
        out[f"ci{int(lvl * 100)}"] = [b - q * se, b + q * se]
    return out


def _residualize(v: np.ndarray, C: np.ndarray | None) -> np.ndarray:
    Z = np.ones((len(v), 1)) if C is None or C.shape[1] == 0 else np.column_stack([np.ones(len(v)), C])
    coef, *_ = np.linalg.lstsq(Z, v, rcond=None)
    return v - Z @ coef


def permutation_p(y: np.ndarray, x: np.ndarray, C: np.ndarray | None, draws: int, seed: int) -> float:
    """Two-sided permutation p for the slope on x after partialling out controls (Frisch-Waugh, permute residualised x)."""
    ry, rx = _residualize(np.asarray(y, float), C), _residualize(np.asarray(x, float), C)
    denom = float(rx @ rx)
    if denom == 0:
        return float("nan")
    obs = abs(float(rx @ ry) / denom)
    rng = np.random.default_rng(seed)
    hits = 0
    for start in range(0, draws, 500):
        k = min(500, draws - start)
        idx = np.argsort(rng.random((k, len(rx))), axis=1)
        betas = np.abs((rx[idx] @ ry) / denom)
        hits += int((betas >= obs - 1e-15).sum())
    return (hits + 1) / (draws + 1)


def bootstrap_indirect(df: pd.DataFrame, x: str, m: str, y: str, controls: Sequence[str], draws: int, seed: int, ci: float = 0.95) -> Dict:
    """Product-of-coefficients indirect effect a*b with an event-level (iid) bootstrap.
    a: m ~ x + controls;  b: y ~ m + x + controls;  direct c': coefficient on x in the second model."""
    rng = np.random.default_rng(seed)
    C = df[list(controls)].to_numpy(float) if controls else np.empty((len(df), 0))
    X1 = np.column_stack([np.ones(len(df)), df[x].to_numpy(float), C])
    X2 = np.column_stack([np.ones(len(df)), df[m].to_numpy(float), df[x].to_numpy(float), C])
    M, Y = df[m].to_numpy(float), df[y].to_numpy(float)

    def est(ix):
        a = np.linalg.lstsq(X1[ix], M[ix], rcond=None)[0][1]
        bb = np.linalg.lstsq(X2[ix], Y[ix], rcond=None)[0]
        return a, bb[1], bb[2]

    a0, b0, c0 = est(np.arange(len(df)))
    sims = np.array([np.prod(est(rng.integers(0, len(df), len(df)))[:2]) for _ in range(draws)])
    lo, hi = np.quantile(sims, [(1 - ci) / 2, 1 - (1 - ci) / 2])
    total = a0 * b0 + c0
    return {"a": float(a0), "b": float(b0), "indirect": float(a0 * b0), "direct": float(c0), "total_implied": float(total),
            "share_mediated": float(a0 * b0 / total) if total != 0 else None, f"ci{int(ci * 100)}": [float(lo), float(hi)],
            "draws": draws, "seed": seed, "n": int(len(df))}


def holm(pvals: Dict[str, float]) -> Dict[str, float]:
    items = sorted(((k, p) for k, p in pvals.items() if p is not None and np.isfinite(p)), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def bh(pvals: Dict[str, float]) -> Dict[str, float]:
    items = sorted(((k, p) for k, p in pvals.items() if p is not None and np.isfinite(p)), key=lambda kv: kv[1])
    m, out, prev = len(items), {}, 1.0
    for i in range(m - 1, -1, -1):
        k, p = items[i]
        prev = min(prev, p * m / (i + 1))
        out[k] = prev
    return out


def sign(x: float) -> int:
    return 0 if x == 0 or not np.isfinite(x) else (1 if x > 0 else -1)


def share(xs: List[bool]) -> float | None:
    return float(np.mean(xs)) if xs else None
