"""Omega 4 bull core (paper research only; see docs/omega4-preregistration.md, fixed before any test).

Omega 3 lags in bull markets because inverse-volatility allocation favours low-volatility funds even in a clear
equity uptrend. Omega 4 adds one stage after selection/allocation and before timing and the Risk Guardian:
while the bull gate is ON, half of the non-TQQQ book is held in QQQ (the core) and the Omega 3 rotation keeps the
other half. While the gate is OFF the weights are exactly Omega 3's.

Bull gate at a decision close: QQQ above its 200-session average AND SPY above its 200-session average AND the
Omega 3 regime cap is 100% (slow state risk-on and fast risk-off not active).
Fixed numbers, not tuned: CORE_SHARE = 0.5, GATE_SMA = 200.
"""
import pandas as pd

BULL4 = dict(core='QQQ', core_share=0.5, gate_sma=200)


def bull_gate(panel, cap, cfg=BULL4):
    R = panel['R']; n = cfg['gate_sma']
    q = (1 + R['QQQ'].fillna(0)).cumprod(); s = (1 + R['SPY'].fillna(0)).cumprod()
    on = (q > q.rolling(n).mean()) & (s > s.rolling(n).mean()) & (cap.reindex(R.index).fillna(0) >= 1.0 - 1e-12)
    return on.fillna(False)


def apply_bull_core(W, gate, cfg=BULL4):
    """W: Omega 3 signal weights (before timing and limits). Returns Omega 4 weights."""
    W = W.copy(); g = gate.reindex(W.index).fillna(False).astype(bool)
    risky = [c for c in W.columns if c != 'CASH']
    rot = [c for c in risky if c != 'TQQQ']
    rest = 1.0 - W['TQQQ']; sh = cfg['core_share']
    W.loc[g, rot] = W.loc[g, rot] * (1 - sh)
    W.loc[g, cfg['core']] = W.loc[g, cfg['core']] + sh * rest[g]
    W['CASH'] = 1.0 - W[risky].sum(axis=1)
    return W
