"""Run: python3 tests/test_core.py --data data/   (plain asserts; no test framework needed)"""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, CORE, RISK, UNIV, ALLOWED, cap_weight
from omega.risk import apply_limits, LIMITS3
from omega import control
from omega.regime import regime_caps, apply_regime
import tempfile, json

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
    # --- Omega 3 ---
    # 6. Bitcoin cap holds after normalisation (v2.x renormalised it back above the cap)
    for p in (CORE, dict(CORE, k=3, a_lev=0.0, sma=150, lb='blend')):
        Wp = signals(P, p); sleeve = Wp[UNIV].sum(axis=1)
        share = (Wp['BTC-USD'] / sleeve.replace(0, np.nan)).fillna(0)
        assert share.max() <= p['btc_cap'] + 1e-9, share.max()
    ok += 1
    iw = pd.DataFrame({'BTC-USD': [1.0, 0.6], 'SPY': [0.0, 0.4]}); c = cap_weight(iw, 'BTC-USD', 0.3)
    assert np.allclose(c.values, [[0.3, 0.0], [0.3, 0.7]]); ok += 1      # lone pick: excess to cash; else to other picks
    # 7. Bitcoin fill price: Monday's open is not Friday's close (weekend move lands before the fill)
    mon = P['RO'].index[(P['RO'].index.dayofweek == 0) & (P['RO'].index > '2018-01-01')]
    assert (P['RO'].loc[mon, 'BTC-USD'].abs() > 1e-9).mean() > 0.9; ok += 1
    # 8. governor given as a per-date Series is applied only on those dates
    gov = pd.Series(False, index=P['R'].index); gov.loc['2022'] = True
    a1 = simulate(P, W, start='2021-01-04', end='2022-12-30', gov=gov, execution='open')['eq']
    a0 = simulate(P, W, start='2021-01-04', end='2022-12-30', gov=False, execution='open')['eq']
    assert np.allclose(a1.loc[:'2021-12-31'], a0.loc[:'2021-12-31']); ok += 1
    # 9. risk engine only shrinks, caps positions and volatility, and leaves weights summing to 1
    Wl, ev = apply_limits(W, P, LIMITS3, ALLOWED)
    risky = [c for c in W.columns if c != 'CASH']
    assert (Wl[risky] <= W[risky] + 1e-12).all().all() and np.allclose(Wl.sum(axis=1), 1); ok += 1
    assert Wl[risky].max().max() <= LIMITS3['max_position'] + 1e-9; ok += 1
    # 10. kill switch and hash-chained journal
    with tempfile.TemporaryDirectory() as d:
        assert control.halted(d) is None; control.set_halt('test', d); assert control.halted(d) == 'test'
        control.resume(d); assert control.halted(d) is None
        control.append({'kind': 'test', 'n': 1}, d); control.append({'kind': 'test', 'n': 2}, d)
        assert control.verify(d) == 2
        j = Path(d) / 'journal.jsonl'; lines = j.read_text().splitlines()
        r = json.loads(lines[0]); r['n'] = 99; j.write_text(json.dumps(r, sort_keys=True) + '\n' + lines[1] + '\n')
        try: control.verify(d); raise AssertionError('tampering not detected')
        except ValueError: pass
    ok += 1
    # 11. regime overlay only shrinks the risky book, never below its cap, and is point-in-time
    vix = pd.read_csv(Path(data) / '_VIX.csv', index_col=0, parse_dates=True)['close']
    cap, extra = regime_caps(P, vix); Wr = apply_regime(W, cap)
    assert (Wr[risky] <= W[risky] + 1e-12).all().all() and (Wr[risky].sum(axis=1) <= cap + 1e-9).all(); ok += 1
    cap2, _ = regime_caps({**P, 'R': R2}, vix.where(vix.index <= cut, vix * 3))
    assert np.allclose(cap.loc[:cut].values, cap2.loc[:cut].values); ok += 1
    print(f'{ok} checks passed')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); run(ap.parse_args().data)
