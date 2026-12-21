"""Omega 3 market-regime overlay (the timing layer), adapted from FinRL-X (AI4Finance-Foundation/FinRL-Trading,
Apache-2.0 licence), src/strategies/adaptive_rotation/market_regime.py and AdaptiveRotationConf_v1.2.2.yaml.

FinRL-X builds every portfolio as one weight vector passed through four contract-preserving stages:
selection -> allocation -> timing -> risk overlay. Soula already had selection (momentum), allocation (inverse
volatility) and, since Omega 3, a risk engine. This module adds the timing stage. It only ever SHRINKS the risky
book (the rest goes to T-bills), so it can never add risk.

Slow regime, read at each weekly decision close, with FinRL-X's default thresholds (not tuned on Soula data):
  risk score = [SPY below its 26-week average] + [SPY 13-week drawdown of 10% or more] + [VIX robust z-score >= 3
  over 3 years]. 0 = risk-on (risky book up to 100%), 1 = neutral (up to 90%), 2-3 = risk-off (up to 70%).
  A new state must hold for 2 consecutive weeks before it is adopted.
Fast risk-off, checked every session: SPY or QQQ down 3% or more over 3 sessions caps the risky book at 50% for up
  to 10 sessions, ending early if SPY rises more than 1% over 3 sessions. This is the only rule in Soula that can
  trade between weekly decisions.
Simplifications versus FinRL-X, stated plainly: SPY stands in for the S&P 500 index; the volatility-shock trigger
of fast risk-off (VIX z and its change) is omitted; FinRL-X's per-group caps and stop-losses are not used, because
Soula's universe is 12 ETFs, not stock groups.
"""
import numpy as np, pandas as pd

REGIME3 = dict(trend_weeks=26, dd_weeks=13, dd_threshold=0.10, vix_years=3, vix_z=3.0, persistence=2,
               caps={0: 1.0, 1: 0.9, 2: 0.7}, fast_lookback=3, fast_threshold=-0.03, fast_cap=0.5,
               fast_days=10, fast_exit=0.01)


def _robust_z(x, window):
    med = x.rolling(window, min_periods=52).median()
    mad = (x - med).abs().rolling(window, min_periods=52).median() * 1.4826
    return (x - med) / mad.replace(0, np.nan)


def regime_caps(panel, vix, cfg=REGIME3):
    """Return (cap, extra_decide): cap[t] = most the risky book may hold after close t; extra_decide[t] = True on
    closes where fast risk-off starts or ends (an extra, mid-week decision)."""
    R = panel['R']; idx = R.index
    spy = (1 + R['SPY'].fillna(0)).cumprod(); qqq = (1 + R['QQQ'].fillna(0)).cumprod()
    wk = idx.to_series().dt.isocalendar(); key = (wk['year'] * 100 + wk['week']).values
    week_end = np.r_[key[1:] != key[:-1], True]
    sw = spy[week_end]; vw = vix.reindex(idx).ffill()[week_end]
    trend = sw < sw.rolling(cfg['trend_weeks']).mean()
    dd = sw / sw.rolling(cfg['dd_weeks']).max() - 1 <= -cfg['dd_threshold']
    vol = _robust_z(vw, cfg['vix_years'] * 52) >= cfg['vix_z']
    score = (trend.astype(int) + dd.astype(int) + vol.fillna(False).astype(int)).clip(upper=2)
    state, cand, run, out = 0, 0, 0, []
    for s in score.values:                         # 2-week persistence before a state change is adopted
        if s == state: cand, run = s, 0
        else:
            run = run + 1 if s == cand else 1; cand = s
            if run >= cfg['persistence']: state, run = s, 0
        out.append(state)
    slow = pd.Series([cfg['caps'][s] for s in out], index=sw.index).reindex(idx).ffill().fillna(1.0)
    # fast risk-off, daily
    n = cfg['fast_lookback']
    shock = ((spy / spy.shift(n) - 1) <= cfg['fast_threshold']) | ((qqq / qqq.shift(n) - 1) <= cfg['fast_threshold'])
    rec = (spy / spy.shift(n) - 1) > cfg['fast_exit']
    fast = np.zeros(len(idx), bool); on, since = False, 0
    for i in range(len(idx)):
        if on:
            since += 1
            if since >= cfg['fast_days'] or rec.iloc[i]: on = False
        if not on and shock.iloc[i]: on, since = True, 0
        fast[i] = on
    fast = pd.Series(fast, index=idx)
    cap = slow.where(~fast, np.minimum(slow, cfg['fast_cap']))
    extra = fast != fast.shift(1, fill_value=False)
    return cap, extra


def apply_regime(W, cap):
    """Scale the risky book down to the cap; the removed weight goes to T-bills."""
    W = W.copy(); risky = [c for c in W.columns if c != 'CASH']
    s = W[risky].sum(axis=1); c = cap.reindex(W.index).fillna(1.0)
    f = (c / s.replace(0, np.nan)).clip(upper=1.0).fillna(1.0)
    W[risky] = W[risky].mul(f, axis=0); W['CASH'] = 1 - W[risky].sum(axis=1)
    return W
