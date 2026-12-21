"""Reproduce every Omega 3 result. Usage: python3 scripts/run_all.py --data data/ [--skip-verify]
Writes outputs/ and outputs/outputs_manifest.json (sha256 of each output).

Two books are run on identical data, costs and execution:
  corrected_v22  v2.2 rules with the three Omega 3 engine fixes (Bitcoin cap, Bitcoin fill price, walk-forward
                 governor) and no new limits. This is arm C of the 2027 experiment.
  omega3         the same plus the Omega 3 risk engine (omega/risk.py LIMITS3). Its files are the main outputs.
Each book runs its own 320-variant walk-forward selection, under its own rules."""
import sys, json, hashlib, itertools, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, stats, CORE, ALLOWED
from omega.risk import apply_limits, LIMITS3, LIMITS_V2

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

def walkforward(P, limits):
    """320-variant sweep, then each January pick the best variant on prior data only and trade it that year."""
    runs = {}; Ws = {}
    for g in GRID:
        p = params(g); W, _ = apply_limits(signals(P, p), P, limits, ALLOWED, rows='week'); Ws[g] = W
        runs[g] = simulate(P, W, gov=p['gov'], **EXEC)['eq']
    picks = []; Wwf = pd.DataFrame(0.0, index=P['R'].index, columns=P['R'].columns)
    gov = pd.Series(False, index=P['R'].index)
    for Y in range(2004, int(P['R'].index[-1].year) + 2):
        sc = {g: score(eq.loc[:f'{Y-1}-12-31']) for g, eq in runs.items()}
        best = max(sc, key=sc.get); p = params(best)
        picks.append(dict(year=Y, **{k: str(v) for k, v in p.items()}, trailing_score=round(sc[best], 4), variants_tested=len(GRID)))
        if Y <= P['R'].index[-1].year:
            Wwf.loc[str(Y)] = Ws[best].loc[str(Y)].values; gov.loc[str(Y)] = bool(p['gov'])
    # Omega 3 fix: the stitched run applies each year's selected governor (v2.x silently dropped it)
    wf = simulate(P, Wwf, start='2004-01-02', log=True, gov=gov, **EXEC)
    return wf, pd.DataFrame(picks), runs

def yearly(eq):
    y = eq.resample('YE').last(); y = pd.concat([pd.Series([eq.iloc[0]], [eq.index[0] - pd.Timedelta(days=1)]), y])
    return y.pct_change().dropna()

def concentration(trades, since):
    t = trades[trades.date >= since]
    return dict(rebalance_dates=int(t.date.nunique()), dates_with_position_over_50pct=int(t[t.weight_after > 0.5 + 1e-9].date.nunique()),
                max_weight_after_trade=float(t.weight_after.max()),
                btc_records_over_30pct=int(((trades.ticker == 'BTC-USD') & (trades.weight_after > 0.30 + 1e-6)).sum()))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default=str(ROOT / 'data')); ap.add_argument('--skip-verify', action='store_true')
    a = ap.parse_args(); out = ROOT / 'outputs'; out.mkdir(exist_ok=True)
    if not a.skip_verify: verify(a.data)
    P = load_panel(a.data); rf = P['rf']; R = P['R']
    books = {}
    for name, lim in [('corrected_v22', LIMITS_V2), ('omega3', LIMITS3)]:
        wf, picks, runs = walkforward(P, lim)
        Wc, clamps = apply_limits(signals(P, CORE), P, lim, ALLOWED)
        core = simulate(P, Wc, start='2000-01-03', log=True, **EXEC)
        books[name] = dict(wf=wf, picks=picks, runs=runs, core=core, Wc=Wc, clamps=clamps)
    # main outputs = Omega 3; the corrected-v2.2 control keeps its walk-forward files under its own prefix
    o3 = books['omega3']; c22 = books['corrected_v22']
    o3['picks'].to_csv(out / 'wf_parameter_selections.csv', index=False)
    c22['picks'].to_csv(out / 'corrected_v22_wf_parameter_selections.csv', index=False)
    o3['clamps'].to_csv(out / 'core_fixed_risk_clamps.csv', index=False)
    for name, o in [('walkforward', o3['wf']), ('core_fixed', o3['core']), ('corrected_v22_walkforward', c22['wf'])]:
        o['valuations'].to_csv(out / f'{name}_daily_valuations.csv', index=False)
        o['weights'].to_csv(out / f'{name}_daily_weights.csv', index_label='date', float_format='%.6f')
        o['trades'].to_csv(out / f'{name}_transactions.csv', index=False)
        pd.DataFrame(o['events'], columns=['date', 'event', 'equity_usd']).to_csv(out / f'{name}_risk_events.csv', index=False)
    # summary, benchmarks and stress tests
    summ = {}
    def bench(w, s): return (1 + sum(R[k].loc[s:].fillna(0) * v for k, v in w.items())).cumprod()
    wf, core = o3['wf'], o3['core']
    summ['walkforward_2004'] = stats(wf['eq'], rf); summ['core_fixed_2000'] = stats(core['eq'], rf)
    summ['corrected_v22_walkforward_2004'] = stats(c22['wf']['eq'], rf); summ['corrected_v22_core_2000'] = stats(c22['core']['eq'], rf)
    summ['SPY_2004'] = stats(bench({'SPY': 1}, '2004-01-02'), rf); summ['SPY_2000'] = stats(bench({'SPY': 1}, '2000-01-03'), rf)
    summ['60_40_2000'] = stats(bench({'SPY': .6, 'IEF': .4}, '2000-01-03'), rf)
    summ['5050_SPY_QQQ_2000'] = stats(bench({'SPY': .5, 'QQQ': .5}, '2000-01-03'), rf)
    summ['core_fixed_2000']['turnover_per_year'] = core['turnover'] / (len(core['eq']) / 252)
    summ['walkforward_2004']['turnover_per_year'] = wf['turnover'] / (len(wf['eq']) / 252)
    summ['corrected_v22_walkforward_2004']['turnover_per_year'] = c22['wf']['turnover'] / (len(c22['wf']['eq']) / 252)
    st = {}; Wc = o3['Wc']
    for ex in ['open', 'close']:
        for dl in [1, 2]:
            st[f'exec_{ex}_delay{dl}'] = stats(simulate(P, Wc, execution=ex, delay=dl, reb='W')['eq'], rf)
    for cm in [2, 3]: st[f'cost_x{cm}'] = stats(simulate(P, Wc, cost_mult=cm, **EXEC)['eq'], rf)
    for ph in range(5):
        s0 = R.index[R.index >= '2000-01-03'][ph]
        st[f'every5_phase{ph}'] = stats(simulate(P, Wc, reb=5, execution='open', start=s0)['eq'], rf)
    st['real_data_only_2011'] = stats(simulate(P, Wc, start='2011-01-03', **EXEC)['eq'], rf)
    Wn, _ = apply_limits(signals({**P, 'R': R.assign(**{'BTC-USD': np.nan})}, CORE), P, LIMITS3, ALLOWED)
    st['no_bitcoin'] = stats(simulate(P, Wn, **EXEC)['eq'], rf)
    summ['stress'] = st
    allv = pd.Series({str(g): stats(eq.loc['2004':], rf)['CAGR'] for g, eq in o3['runs'].items()})
    summ['grid_cagr_2004'] = dict(median=allv.median(), p10=allv.quantile(.1), p90=allv.quantile(.9), n=len(allv))
    spy = bench({'SPY': 1}, '2000-01-03')
    yt = pd.DataFrame({'walkforward': yearly(wf['eq']), 'corrected_v22_walkforward': yearly(c22['wf']['eq']),
                       'core_fixed': yearly(core['eq']), 'SPY': yearly(spy)})
    yt.index = yt.index.year; yt.round(5).to_csv(out / 'calendar_year_returns.csv', index_label='year')
    w = yt.dropna(); summ['walkforward_vs_spy_years'] = dict(beat=int((w.walkforward > w.SPY).sum()), of=len(w), median_gap=float((w.walkforward - w.SPY).median()), mean_gap=float((w.walkforward - w.SPY).mean()))
    # sensitivity checks raised by the Dec 20, 2026 outside review
    def cagr(r): return float((1 + r).prod() ** (1 / len(r)) - 1)
    sens = {}
    for col in ['walkforward', 'corrected_v22_walkforward', 'SPY']:
        y = yt[col].dropna()
        sens[col] = {'2004-2025': cagr(y.loc[2004:2025]), '2004-2025_ex2008': cagr(y.loc[2004:2025].drop(2008)),
                     '2016-2025': cagr(y.loc[2016:2025]), '2023-2025': cagr(y.loc[2023:2025]),
                     'growth_of_10k_2023_to_latest': float(10000 * (1 + y.loc[2023:]).prod())}
    summ['sensitivity'] = sens
    summ['concentration'] = {'omega3_walkforward': concentration(wf['trades'], '2023-01-01'),
                             'corrected_v22_walkforward': concentration(c22['wf']['trades'], '2023-01-01')}
    summ['selection_for_next_year'] = {'omega3': o3['picks'].iloc[-1].to_dict(), 'corrected_v22': c22['picks'].iloc[-1].to_dict()}
    summ['risk_limits'] = {'omega3': LIMITS3, 'corrected_v22': LIMITS_V2}
    (out / 'summary.json').write_text(json.dumps(summ, indent=1, default=lambda x: x if not hasattr(x, 'item') else x.item()))
    man = {p.name: sha(p) for p in sorted(out.glob('*')) if p.name != 'outputs_manifest.json'}
    (out / 'outputs_manifest.json').write_text(json.dumps(man, indent=1))
    keys = ['walkforward_2004', 'corrected_v22_walkforward_2004', 'core_fixed_2000', 'corrected_v22_core_2000', 'SPY_2004']
    print(json.dumps({k: {kk: round(vv, 4) for kk, vv in summ[k].items()} for k in keys}, indent=1))
    print(json.dumps({k: summ[k] for k in ['sensitivity', 'concentration', 'selection_for_next_year']}, indent=1, default=str))
if __name__ == '__main__': main()
