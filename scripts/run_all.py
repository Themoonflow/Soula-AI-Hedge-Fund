"""Reproduce every Omega v2.1 result. Usage: python3 scripts/run_all.py --data data/ [--skip-verify]
Writes outputs/ and outputs/outputs_manifest.json (sha256 of each output)."""
import sys, json, hashlib, itertools, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, stats, CORE

EXEC = dict(execution='open', reb='W', delay=1, risk=True)   # primary: decide Friday close, trade next session open
GRID = [g for g in itertools.product([150, 200], [126, 'blend'], [2, 3], [0, 0.3, 0.6], [0.4, 0.6], [0, 0.25], [True, False], [0.15, 0.3])
        if not (g[3] == 0 and g[4] == 0.6)]
def params(g): return dict(sma=g[0], lb=g[1], k=g[2], a_lev=g[3], vt=g[4], short=g[5], gov=g[6], btc_cap=g[7])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify(data):
    man = json.loads((ROOT / 'data_manifest' / 'manifest.json').read_text()); bad = []
    for f in man['files']:
        p = Path(data) / f['file']
        if not p.exists() or sha(p) != f['sha256']: bad.append(f['file'])
    if bad: print('WARNING: data differs from the archived version for', len(bad), 'files:', bad[:8], '... results may differ')
    else: print('Data verified against manifest', man['version'])

def score(eq):
    yrs = len(eq) / 252; c = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1; dd = (eq / eq.cummax() - 1).min()
    return c - (2 * (abs(dd) - 0.25) if dd < -0.25 else 0)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default=str(ROOT / 'data')); ap.add_argument('--skip-verify', action='store_true')
    a = ap.parse_args(); out = ROOT / 'outputs'; out.mkdir(exist_ok=True)
    if not a.skip_verify: verify(a.data)
    P = load_panel(a.data); rf = P['rf']
    # 1. parameter sweep (each variant simulated with the primary execution and risk rules)
    runs = {}; Ws = {}
    for g in GRID:
        p = params(g); W = signals(P, p); Ws[g] = W
        runs[g] = simulate(P, W, gov=p['gov'], **EXEC)['eq']
    # 2. walk-forward: each January pick the best variant on all prior data, trade it that year unseen
    picks = []; Wwf = pd.DataFrame(0.0, index=P['R'].index, columns=P['R'].columns); gov_years = {}
    for Y in range(2004, int(P['R'].index[-1].year) + 1):
        sc = {g: score(eq.loc[:f'{Y-1}-12-31']) for g, eq in runs.items()}
        best = max(sc, key=sc.get); p = params(best)
        picks.append(dict(year=Y, **{k: str(v) for k, v in p.items()}, trailing_score=round(sc[best], 4), variants_tested=len(GRID)))
        Wwf.loc[str(Y)] = Ws[best].loc[str(Y)].values
    # warm-up rows before 2004 use the first pick's weights so the first trade happens in Jan 2004
    pd.DataFrame(picks).to_csv(out / 'wf_parameter_selections.csv', index=False)
    wf = simulate(P, Wwf, start='2004-01-02', log=True, **EXEC)
    core = simulate(P, signals(P, CORE), start='2000-01-03', log=True, **EXEC)
    for name, o in [('walkforward', wf), ('core_fixed', core)]:
        o['valuations'].to_csv(out / f'{name}_daily_valuations.csv', index=False)
        o['weights'].to_csv(out / f'{name}_daily_weights.csv', index_label='date', float_format='%.6f')
        o['trades'].to_csv(out / f'{name}_transactions.csv', index=False)
        pd.DataFrame(o['events']).to_csv(out / f'{name}_risk_events.csv', index=False)
    # 3. summary, benchmarks and stress tests
    R = P['R']; summ = {}
    def bench(w, s): return (1 + sum(R[k].loc[s:].fillna(0) * v for k, v in w.items())).cumprod()
    summ['walkforward_2004'] = stats(wf['eq'], rf); summ['core_fixed_2000'] = stats(core['eq'], rf)
    summ['SPY_2004'] = stats(bench({'SPY': 1}, '2004-01-02'), rf); summ['SPY_2000'] = stats(bench({'SPY': 1}, '2000-01-03'), rf)
    summ['60_40_2000'] = stats(bench({'SPY': .6, 'IEF': .4}, '2000-01-03'), rf)
    summ['5050_SPY_QQQ_2000'] = stats(bench({'SPY': .5, 'QQQ': .5}, '2000-01-03'), rf)
    yrs = (len(core['eq']) / 252); summ['core_fixed_2000']['turnover_per_year'] = core['turnover'] / yrs
    summ['walkforward_2004']['turnover_per_year'] = wf['turnover'] / (len(wf['eq']) / 252)
    st = {}
    Wc = signals(P, CORE)
    for ex in ['open', 'close']:
        for dl in [1, 2]:
            st[f'exec_{ex}_delay{dl}'] = stats(simulate(P, Wc, execution=ex, delay=dl, reb='W')['eq'], rf)
    for cm in [2, 3]: st[f'cost_x{cm}'] = stats(simulate(P, Wc, cost_mult=cm, **EXEC)['eq'], rf)
    for ph in range(5):
        s0 = R.index[R.index >= '2000-01-03'][ph]
        st[f'every5_phase{ph}'] = stats(simulate(P, Wc, reb=5, execution='open', start=s0)['eq'], rf)
    st['real_data_only_2011'] = stats(simulate(P, Wc, start='2011-01-03', **EXEC)['eq'], rf)
    Wn = signals({**P, 'R': R.assign(**{'BTC-USD': np.nan})}, CORE)
    st['no_bitcoin'] = stats(simulate(P, Wn, **EXEC)['eq'], rf)
    summ['stress'] = st
    allv = pd.Series({str(g): stats(eq.loc['2004':], rf)['CAGR'] for g, eq in runs.items()})
    summ['grid_cagr_2004'] = dict(median=allv.median(), p10=allv.quantile(.1), p90=allv.quantile(.9), n=len(allv))
    # calendar years
    def yearly(eq): y = eq.resample('YE').last(); y = pd.concat([pd.Series([eq.iloc[0]], [eq.index[0] - pd.Timedelta(days=1)]), y]); return y.pct_change().dropna()
    yt = pd.DataFrame({'walkforward': yearly(wf['eq']), 'core_fixed': yearly(core['eq']), 'SPY': yearly(bench({'SPY': 1}, '2000-01-03'))})
    yt.index = yt.index.year; yt.round(5).to_csv(out / 'calendar_year_returns.csv', index_label='year')
    w = yt.dropna(); summ['walkforward_vs_spy_years'] = dict(beat=int((w.walkforward > w.SPY).sum()), of=len(w), median_gap=float((w.walkforward - w.SPY).median()), mean_gap=float((w.walkforward - w.SPY).mean()))
    (out / 'summary.json').write_text(json.dumps(summ, indent=1, default=float))
    man = {p.name: sha(p) for p in sorted(out.glob('*')) if p.name != 'outputs_manifest.json'}
    (out / 'outputs_manifest.json').write_text(json.dumps(man, indent=1))
    print(json.dumps({k: {kk: round(vv, 4) for kk, vv in v.items()} if isinstance(v, dict) and k != 'stress' else v for k, v in summ.items() if k != 'stress'}, indent=1, default=float))
    print(json.dumps({k: {kk: round(vv, 3) for kk, vv in v.items() if kk in ('CAGR', 'MaxDD', 'Sharpe')} for k, v in st.items()}, indent=1, default=float))
if __name__ == '__main__': main()
