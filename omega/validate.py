"""Omega 3 validation suite, adapted from Vibe-Trading (HKUDS/Vibe-Trading, MIT licence):
agent/src/quantlib/multipletesting.py (deflated Sharpe), agent/backtest/validation.py (bootstrap confidence
intervals, walk-forward) and its Research Lab "train, select, freeze, test" workflow.

Each test asks a question a sceptical reviewer would ask:
* deflated_sharpe: we searched hundreds of variants. Is the winner's Sharpe still above what the best of that many
  random strategies would show by luck? (Bailey and Lopez de Prado, 2014.)
* bootstrap_excess: how sure are we that the strategy beat SPY at all? Stationary block bootstrap of daily
  excess returns, so runs of good or bad days stay together.
* holdout: pick parameters on 2004-2018 only, freeze them, and report 2019 onward once, untouched.
"""
from math import sqrt, exp
from statistics import NormalDist
import numpy as np, pandas as pd

N = NormalDist()
EULER = 0.5772156649015329


def expected_max_sharpe(n_trials, sr_std):
    """Expected maximum of n_trials Sharpe ratios with zero true skill (per-observation units)."""
    if n_trials < 2: return 0.0
    return sr_std * ((1 - EULER) * N.inv_cdf(1 - 1 / n_trials) + EULER * N.inv_cdf(1 - 1 / (n_trials * exp(1))))


def deflated_sharpe(returns, n_trials, trial_daily_sharpes):
    """Probability that the true Sharpe exceeds the luck bar set by n_trials. > 0.95 'survives'."""
    r = pd.Series(returns).dropna(); T = len(r)
    sr = r.mean() / r.std(); sk = float(r.skew()); ku = float(r.kurt()) + 3
    bar = expected_max_sharpe(n_trials, float(np.std(trial_daily_sharpes, ddof=1)))
    z = (sr - bar) * sqrt(T - 1) / sqrt(max(1 - sk * sr + (ku - 1) / 4 * sr * sr, 1e-12))
    dsr = N.cdf(z)
    return dict(annual_sharpe=sr * sqrt(252), luck_bar_annual_sharpe=bar * sqrt(252), n_trials=n_trials,
                deflated_sharpe_probability=dsr, survives_95=bool(dsr > 0.95))


def bootstrap_excess(strategy_returns, benchmark_returns, n=2000, block=21, seed=7):
    """Stationary block bootstrap of the annualised mean daily excess return over the benchmark."""
    x = (pd.Series(strategy_returns) - pd.Series(benchmark_returns)).dropna().values; T = len(x)
    rng = np.random.default_rng(seed); p = 1 / block; out = np.empty(n)
    ar = np.arange(T)
    for b in range(n):
        new = rng.random(T) < p; new[0] = True
        bid = np.cumsum(new) - 1; first = np.nonzero(new)[0]
        starts = rng.integers(T, size=len(first))
        idx = (starts[bid] + ar - first[bid]) % T
        out[b] = x[idx].mean() * 252
    return dict(mean_annual_excess=float(x.mean() * 252), ci_5=float(np.quantile(out, .05)), ci_95=float(np.quantile(out, .95)),
                prob_excess_le_0=float((out <= 0).mean()), resamples=n, block_days=block)


def window_stats(eq, rf, start, end):
    e = eq.loc[start:end]; r = e.pct_change().dropna(); yrs = len(r) / 252
    ex = r - rf.reindex(r.index)
    dd = (e / e.cummax() - 1).min()
    cagr = (e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1
    return dict(cumulative=float(e.iloc[-1] / e.iloc[0]), CAGR=float(cagr), Vol=float(r.std() * sqrt(252)),
                Sharpe=float(ex.mean() / ex.std() * sqrt(252)), MaxDD=float(dd), Calmar=float(cagr / abs(dd)),
                win_rate_days=float((r > 0).mean()))
