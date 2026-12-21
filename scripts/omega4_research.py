"""Run the pre-registered Omega 4 history test once, next to Omega 3 on identical data, costs and execution.
Usage: python3 scripts/omega4_research.py --data data/
Writes outputs/omega4/ (summary.json, daily valuations, transactions, walk-forward picks)."""
import sys, json, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, stats, ALLOWED
from omega.risk import apply_limits, LIMITS3
from omega.regime import regime_caps, apply_regime
from omega.bull import bull_gate, apply_bull_core
from omega import validate as V
sys.path.insert(0, str(ROOT / "scripts")); from run_all import GRID, params, score, EXEC, yearly

def build(P, p, reg, gate, rows='all'):
    W = signals(P, p)
    if gate is not None: W = apply_bull_core(W, gate)
    W = apply_regime(W, reg[0])
    return apply_limits(W, P, LIMITS3, ALLOWED, rows=rows)[0]

def walkforward(P, reg, gate):
    ex = dict(EXEC, extra_decide=reg[1]); runs, Ws = {}, {}
    for g in GRID:
        p = params(g); W = build(P, p, reg, gate, rows='week'); Ws[g] = W
        runs[g] = simulate(P, W, gov=p['gov'], **ex)['eq']
    picks = []; Wwf = pd.DataFrame(0.0, index=P['R'].index, columns=P['R'].columns); gov = pd.Series(False, index=P['R'].index)
    last = int(P['R'].index[-1].year)
    for Y in range(2004, last + 2):
        sc = {g: score(eq.loc[:f'{Y-1}-12-31']) for g, eq in runs.items()}
        best = max(sc, key=sc.get); p = params(best)
        picks.append(dict(year=Y, **{k: str(v) for k, v in p.items()}))
        if Y <= last: Wwf.loc[str(Y)] = Ws[best].loc[str(Y)].values; gov.loc[str(Y)] = bool(p['gov'])
    wf = simulate(P, Wwf, start='2004-01-02', log=True, gov=gov, **ex)
    sc = {g: score(eq.loc[:'2018-12-31']) for g, eq in runs.items()}; hold = max(sc, key=sc.get)
    return wf, pd.DataFrame(picks), runs, hold

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default=str(ROOT / 'data')); a = ap.parse_args()
    out = ROOT / 'outputs' / 'omega4'; out.mkdir(parents=True, exist_ok=True)
    P = load_panel(a.data); rf = P['rf']; R = P['R']
    vix = pd.read_csv(Path(a.data) / '_VIX.csv', index_col=0, parse_dates=True)['close']
    reg = regime_caps(P, vix); gate = bull_gate(P, reg[0])
    res = {}; eqs = {}
    for name, gt in [('omega3', None), ('omega4', gate)]:
        wf, picks, runs, hold = walkforward(P, reg, gt)
        eq = wf['eq'] / wf['eq'].iloc[0] * 10000; eqs[name] = eq
        picks.to_csv(out / f'{name}_wf_parameter_selections.csv', index=False)
        wf['valuations'].to_csv(out / f'{name}_walkforward_daily_valuations.csv', index=False)
        wf['trades'].to_csv(out / f'{name}_walkforward_transactions.csv', index=False)
        Wb = build(P, params(hold), reg, gt)
        st = {'cost_x2': stats(simulate(P, Wb, cost_mult=2, start='2004-01-02', extra_decide=reg[1], gov=params(hold)['gov'], **EXEC)['eq'], rf),
              'delay2': stats(simulate(P, Wb, start='2004-01-02', extra_decide=reg[1], gov=params(hold)['gov'], **{**EXEC, 'delay': 2})['eq'], rf)}
        res[name] = dict(walkforward_2004=stats(eq, rf), final_usd_from_10k=float(eq.iloc[-1]),
                         turnover_per_year=wf['turnover'] / (len(eq) / 252), cost_usd_on_10k=wf['cost_usd'] / wf['eq'].iloc[0] * 10000,
                         wf_2019_on=V.window_stats(eq, rf, '2019-01-02', None), wf_2023_on=V.window_stats(eq, rf, '2023-01-03', None),
                         holdout_2019_on=dict(params_chosen_on_2004_2018=params(hold), **V.window_stats(runs[hold], rf, '2019-01-02', None)),
                         stress_holdout_params_2004=st, calendar_years={str(k.year): float(v) for k, v in yearly(eq).items()},
                         events=wf['events'])
        print(name, 'done', flush=True)
    for t in ['SPY', 'QQQ']:
        eq = 10000 * (1 + R[t].loc['2004-01-02':].fillna(0)).cumprod(); eqs[t] = eq
        res[t] = dict(walkforward_2004=stats(eq, rf), final_usd_from_10k=float(eq.iloc[-1]), wf_2019_on=V.window_stats(eq, rf, '2019-01-02', None),
                      wf_2023_on=V.window_stats(eq, rf, '2023-01-03', None), calendar_years={str(k.year): float(v) for k, v in yearly(eq).items()})
    r4 = eqs['omega4'].pct_change().dropna(); r3 = eqs['omega3'].pct_change().dropna()
    res['omega4_vs_omega3_bootstrap'] = V.bootstrap_excess(r4, r3)
    res['omega4_vs_QQQ_bootstrap'] = V.bootstrap_excess(r4, eqs['QQQ'].pct_change().dropna())
    res['bull_gate_share_of_days_2004_on'] = float(gate.loc['2004':].mean())
    res['data_through'] = R.index[-1].date().isoformat()
    pd.DataFrame(eqs).to_csv(out / 'equity_from_10k.csv', index_label='date', float_format='%.2f')
    (out / 'summary.json').write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: (v.get('walkforward_2004'), v.get('wf_2019_on')) for k, v in res.items() if isinstance(v, dict) and 'walkforward_2004' in v}, indent=1, default=str))

if __name__ == '__main__': main()
