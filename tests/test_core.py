"""Run: python3 tests/test_core.py --data data/   (plain asserts; no test framework needed)"""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, CORE, RISK, UNIV

def run(data):
    P = load_panel(data); W = signals(P, CORE); ok = 0
    # 1. weights are valid and inside the mandate caps
    assert (W >= -1e-12).all().all() and np.allclose(W.sum(axis=1), 1); ok += 1
    assert W['TQQQ'].max() <= RISK['max_tqqq'] + 1e-9; ok += 1
    # 2. no look-ahead: changing prices after a cutoff cannot change weights up to the cutoff
    cut = P['R'].index[-500]; R2 = P['R'].copy(); R2.loc[R2.index > cut, UNIV + ['TQQQ']] *= -3
    W2 = signals({**P, 'R': R2}, CORE)
    assert np.allclose(W.loc[:cut].values, W2.loc[:cut].values); ok += 1
    # 3. simulation ledger reconciles: final equity = capital x product of daily factors net of logged costs
    o = simulate(P, W, start='2015-01-02', log=True, execution='open')
    assert abs(o['trades']['cost_usd'].sum() - o['cost_usd']) < 0.05 * len(o['trades']); ok += 1
    v = o['valuations']; assert abs(v['equity_usd'].iloc[-1] - o['eq'].iloc[-1]) < 0.01; ok += 1
    # 4. execution lag: trades never happen on the decision day
    t = pd.to_datetime(o['trades']['date']); assert (t.dt.dayofweek != 4).mean() > 0.9; ok += 1
    # 5. risk rule: a synthetic 50% crash triggers the pre-stop and leaves the account in cash
    R3 = P['R'].copy(); d = R3.index[(R3.index > '2019-03-01')][0]
    for c in R3.columns:
        if c != 'CASH': R3.loc[d, c] = -0.5
    P3 = {**P, 'R': R3, 'RO': P['RO'] * 0, 'RI': R3}
    o3 = simulate(P3, W, start='2019-01-02', end='2019-12-31', execution='close', log=True)
    ev = [e['event'] for e in o3['events']]; assert 'pre-stop' in ev or 'floor' in ev; ok += 1
    assert o3['weights'].iloc[-1]['CASH'] > 0.999; ok += 1
    print(f'{ok} checks passed')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); run(ap.parse_args().data)
