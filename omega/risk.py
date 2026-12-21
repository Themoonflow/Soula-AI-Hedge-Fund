"""Omega 3 risk engine: hard limits that the signals (and any AI analyst) cannot override.

Adapted from the design of virattt/ai-hedge-fund (MIT licence), hedge_fund/risk/limits.py:
"conviction requests, risk disposes". Every stage here only SHRINKS exposure, and exposure removed
by a clamp goes to T-bills (CASH). It is never redistributed to other assets, because that would let
the risk stage add risk. Every clamp that fires is recorded so that each one can be explained.

The backtest (scripts/run_all.py) and the live ticket (omega/live.py) both call apply_limits(), so the
same arithmetic runs in both. Stages, in order:

1. Mandate whitelist: any weight outside ALLOWED is moved to cash.
2. Leverage cap: TQQQ at most max_tqqq.
3. Per-position cap: no asset above max_position of the account (T-bills exempt).
4. Portfolio volatility cap: if the book's modelled annualised volatility (60-session covariance, data up
   to and including the decision close) is above max_vol, every risky weight is scaled down by one factor.
5. Gross cap: risky weights sum to at most max_gross (1.0 = no borrowing).

The drawdown governor (halve the book 15% below peak, restore above -8%) acts on account value, which
only the simulator and the live ticket know, so it lives in omega.core.simulate and omega.live.
"""
import numpy as np, pandas as pd

# Omega 3 defaults. Declared on Dec 21, 2026 BEFORE the corrected backtest was run, and not optimised:
# they are safety rules, not return parameters, so they stay out of the walk-forward grid.
LIMITS3 = dict(max_position=0.50, max_vol=0.30, max_gross=1.0, max_tqqq=0.30, vol_window=60)
# v2.2 behaviour: only the whitelist, TQQQ and gross caps (signals() already caps Bitcoin).
LIMITS_V2 = dict(max_position=None, max_vol=None, max_gross=1.0, max_tqqq=0.30, vol_window=60)
CASH_COLS = ('CASH',)


def apply_limits(W, panel, limits, allowed=None, rows='all'):
    """Clamp target weights W (rows = decision closes, columns = assets incl. CASH).
    rows='week' computes the volatility stage only on the last session of each week (the only rows a weekly
    rebalance reads) and the final row, which keeps the 320-variant walk-forward sweep fast.
    Returns (clamped weights, DataFrame of clamp events: date, limit, ticker, before, after)."""
    W = W.copy().fillna(0.0)
    cols = list(W.columns)
    risky = [c for c in cols if c not in CASH_COLS]
    ev = []

    def note(mask, limit, ticker, before, after):
        for d in W.index[mask]:
            ev.append(dict(date=d.date().isoformat(), limit=limit, ticker=ticker,
                           before=round(float(before.loc[d]), 6), after=round(float(after.loc[d]), 6)))

    if allowed is not None:
        for c in risky:
            if c not in allowed:
                m = W[c] > 1e-12
                if m.any():
                    note(m, 'whitelist', c, W[c], W[c] * 0); W.loc[m, c] = 0.0
    if limits.get('max_tqqq') is not None and 'TQQQ' in W:
        m = W['TQQQ'] > limits['max_tqqq'] + 1e-12
        if m.any():
            after = W['TQQQ'].clip(upper=limits['max_tqqq']); note(m, 'max_tqqq', 'TQQQ', W['TQQQ'], after); W['TQQQ'] = after
    cap = limits.get('max_position')
    if cap is not None:
        for c in risky:
            m = W[c] > cap + 1e-12
            if m.any():
                after = W[c].clip(upper=cap); note(m, 'max_position', c, W[c], after); W[c] = after
    mv = limits.get('max_vol')
    if mv is not None:
        R = panel['R'].reindex(columns=cols).fillna(0.0)
        n = limits.get('vol_window', 60)
        Rv = R.values; pos = {d: i for i, d in enumerate(R.index)}
        vol = pd.Series(np.nan, index=W.index)
        Wv = W[risky].values; ri = [cols.index(c) for c in risky]
        if rows == 'week':
            wk = W.index.to_series().dt.isocalendar(); key = (wk['year'] * 100 + wk['week']).values
            todo = np.nonzero(np.r_[key[1:] != key[:-1], True])[0]
        else:
            todo = range(len(W.index))
        for k in todo:
            d = W.index[k]; i = pos.get(d)
            if i is None or i < n: continue
            held = np.nonzero(Wv[k] > 1e-9)[0]
            if not len(held): continue
            x = Rv[i - n + 1:i + 1][:, [ri[h] for h in held]]
            C = np.atleast_2d(np.cov(x, rowvar=False)) * 252
            w = Wv[k, held]; vol.iloc[k] = float(np.sqrt(max(w @ C @ w, 0.0)))
        m = (vol > mv).fillna(False)
        if m.any():
            f = (mv / vol).where(m, 1.0)
            note(m, 'max_vol', None, vol, vol.where(~m, mv))
            W[risky] = W[risky].mul(f, axis=0)
    g = W[risky].sum(axis=1); mg = limits.get('max_gross', 1.0)
    m = g > mg + 1e-12
    if m.any():
        note(m, 'max_gross', None, g, g.where(~m, mg)); W[risky] = W[risky].mul((mg / g).where(m, 1.0), axis=0)
    W['CASH'] = 1.0 - W[risky].sum(axis=1)
    assert (W[risky] >= -1e-12).all().all(), 'risk engine produced a negative weight'
    return W, pd.DataFrame(ev, columns=['date', 'limit', 'ticker', 'before', 'after'])
