"""Reproduce every Omega 3 result. Usage: python3 scripts/run_all.py --data data/ [--skip-verify]
Writes outputs/ and outputs/outputs_manifest.json (sha256 of each output).

Three books are run on identical data, costs and execution, each with its own 320-variant walk-forward selection:
  corrected_v22  v2.2 rules with the three engine fixes (Bitcoin cap, Bitcoin fill price, walk-forward governor)
                 and no new limits. The live account's rules (arm C of the 2027 experiment).
  omega3_risk    + the risk engine (omega/risk.py LIMITS3). The first Omega 3 draft (Dec 21, 2026 morning).
  omega3         + the FinRL-X-style regime overlay (omega/regime.py). Omega 3. Its files are the main outputs.
Then the Vibe-Trading-style validation suite (omega/validate.py) and a same-window comparison with FinRL-X's
published results."""
import sys, json, hashlib, itertools, argparse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from omega.core import load_panel, signals, simulate, stats, CORE, ALLOWED
from omega.risk import apply_limits, LIMITS3, LIMITS_V2
from omega.regime import regime_caps, apply_regime
from omega import validate as V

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

def build(P, p, limits, reg, rows='all'):
    W = signals(P, p)
    if reg is not None: W = apply_regime(W, reg[0])
    return apply_limits(W, P, limits, ALLOWED, rows=rows)

def walkforward(P, limits, reg):
    """320-variant sweep, then each January pick the best variant on prior data only and trade it that year."""
    ex = dict(EXEC, extra_decide=reg[1] if reg is not None else None)
    runs = {}; Ws = {}
    for g in GRID:
        p = params(g); W, _ = build(P, p, limits, reg, rows='week'); Ws[g] = W
        runs[g] = simulate(P, W, gov=p['gov'], **ex)['eq']
    picks = []; Wwf = pd.DataFrame(0.0, index=P['R'].index, columns=P['R'].columns)
    gov = pd.Series(False, index=P['R'].index)
    for Y in range(2004, int(P['R'].index[-1].year) + 2):
        sc = {g: score(eq.loc[:f'{Y-1}-12-31']) for g, eq in runs.items()}
        best = max(sc, key=sc.get); p = params(best)
        picks.append(dict(year=Y, **{k: str(v) for k, v in p.items()}, trailing_score=round(sc[best], 4), variants_tested=len(GRID)))
        if Y <= P['R'].index[-1].year:
            Wwf.loc[str(Y)] = Ws[best].loc[str(Y)].values; gov.loc[str(Y)] = bool(p['gov'])
    # the stitched run applies each year's selected governor (v2.x silently dropped it)
    wf = simulate(P, Wwf, start='2004-01-02', log=True, gov=gov, **ex)
    return wf, pd.DataFrame(picks), runs

def yearly(eq):
    y = eq.resample('YE').last(); y = pd.concat([pd.Series([eq.iloc[0]], [eq.index[0] - pd.Timedelta(days=1)]), y])
    return y.pct_change().dropna()

def concentration(trades, since):
    t = trades[trades.date >= since]
    return dict(rebalance_dates=int(t.date.nunique()), dates_with_position_over_50pct=int(t[t.weight_after > 0.5 + 1e-9].date.nunique()),
                max_weight_after_trade=float(t.weight_after.max()),
                btc_records_over_30pct=int(((trades.ticker == 'BTC-USD') & (trades.weight_after > 0.30 + 1e-6)).sum()))

def cagr(r): return float((1 + r).prod() ** (1 / len(r)) - 1)

BOOKS = [('corrected_v22', LIMITS_V2, False), ('omega3_risk', LIMITS3, False), ('omega3', LIMITS3, True)]
FINRLX = {'window': ['2018-01-02', '2025-10-31'], 'source': 'https://github.com/AI4Finance-Foundation/FinRL-Trading README, Results (Jan 2018 - Oct 2025), revision 4409abe',
          'Rolling Strategy': dict(cumulative=5.98, CAGR=.2585, Vol=.2785, Sharpe=.93, MaxDD=-.3895, Calmar=.66),
          'Adaptive Rotation': dict(cumulative=4.80, CAGR=.2232, Vol=.2030, Sharpe=1.10, MaxDD=-.2146, Calmar=1.04),
          'QQQ (their data)': dict(cumulative=4.02, CAGR=.1956, Vol=.2420, Sharpe=.81, MaxDD=-.3512, Calmar=.56),
          'SPY (their data)': dict(cumulative=2.80, CAGR=.1414, Vol=.1961, Sharpe=.72, MaxDD=-.3372, Calmar=.42)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default=str(ROOT / 'data')); ap.add_argument('--skip-verify', action='store_true')
    a = ap.parse_args(); out = ROOT / 'outputs'; out.mkdir(exist_ok=True)
    if not a.skip_verify: verify(a.data)
    P = load_panel(a.data); rf = P['rf']; R = P['R']
    vix = pd.read_csv(Path(a.data) / '_VIX.csv', index_col=0, parse_dates=True)['close']
    reg = regime_caps(P, vix)
    books = {}
    for name, lim, use_reg in BOOKS:
        r = reg if use_reg else None
        wf, picks, runs = walkforward(P, lim, r)
        Wc, clamps = build(P, CORE, lim, r)
        core = simulate(P, Wc, start='2000-01-03', log=True, extra_decide=r[1] if r else None, **EXEC)
        books[name] = dict(wf=wf, picks=picks, runs=runs, core=core, Wc=Wc, clamps=clamps, reg=r)
        print(name, 'done', flush=True)
    o3, c22, o3r = books['omega3'], books['corrected_v22'], books['omega3_risk']
    o3['picks'].to_csv(out / 'wf_parameter_selections.csv', index=False)
    c22['picks'].to_csv(out / 'corrected_v22_wf_parameter_selections.csv', index=False)
    o3r['picks'].to_csv(out / 'omega3_risk_wf_parameter_selections.csv', index=False)
    o3['clamps'].to_csv(out / 'core_fixed_risk_clamps.csv', index=False)
    reg[0].rename('max_risky_weight').to_frame().assign(fast_risk_off_edge=reg[1]).to_csv(out / 'regime_overlay.csv', index_label='date')
    for name, o in [('walkforward', o3['wf']), ('core_fixed', o3['core']), ('corrected_v22_walkforward', c22['wf'])]:
        o['valuations'].to_csv(out / f'{name}_daily_valuations.csv', index=False)
        o['weights'].to_csv(out / f'{name}_daily_weights.csv', index_label='date', float_format='%.6f')
        o['trades'].to_csv(out / f'{name}_transactions.csv', index=False)
        pd.DataFrame(o['events'], columns=['date', 'event', 'equity_usd']).to_csv(out / f'{name}_risk_events.csv', index=False)
    summ = {}
    def bench(w, s): return (1 + sum(R[k].loc[s:].fillna(0) * v for k, v in w.items())).cumprod()
    spy04, qqq04 = bench({'SPY': 1}, '2004-01-02'), bench({'QQQ': 1}, '2004-01-02')
    for name in books:
        b = books[name]; key = 'walkforward_2004' if name == 'omega3' else f'{name}_walkforward_2004'
        summ[key] = stats(b['wf']['eq'], rf); summ[key]['turnover_per_year'] = b['wf']['turnover'] / (len(b['wf']['eq']) / 252)
        ck = 'core_fixed_2000' if name == 'omega3' else f'{name}_core_2000'
        summ[ck] = stats(b['core']['eq'], rf); summ[ck]['turnover_per_year'] = b['core']['turnover'] / (len(b['core']['eq']) / 252)
    summ['SPY_2004'] = stats(spy04, rf); summ['QQQ_2004'] = stats(qqq04, rf); summ['SPY_2000'] = stats(bench({'SPY': 1}, '2000-01-03'), rf)
    summ['60_40_2000'] = stats(bench({'SPY': .6, 'IEF': .4}, '2000-01-03'), rf)
    summ['5050_SPY_QQQ_2000'] = stats(bench({'SPY': .5, 'QQQ': .5}, '2000-01-03'), rf)
    # stress tests on Omega 3 Core settings
    st = {}; Wc = o3['Wc']; exo = dict(extra_decide=reg[1])
    for ex in ['open', 'close']:
        for dl in [1, 2]:
            st[f'exec_{ex}_delay{dl}'] = stats(simulate(P, Wc, execution=ex, delay=dl, reb='W', **exo)['eq'], rf)
    for cm in [2, 3]: st[f'cost_x{cm}'] = stats(simulate(P, Wc, cost_mult=cm, **EXEC, **exo)['eq'], rf)
    for ph in range(5):
        s0 = R.index[R.index >= '2000-01-03'][ph]
        st[f'every5_phase{ph}'] = stats(simulate(P, Wc, reb=5, execution='open', start=s0, **exo)['eq'], rf)
    st['real_data_only_2011'] = stats(simulate(P, Wc, start='2011-01-03', **EXEC, **exo)['eq'], rf)
    Wn, _ = build({**P, 'R': R.assign(**{'BTC-USD': np.nan})}, CORE, LIMITS3, reg)
    st['no_bitcoin'] = stats(simulate(P, Wn, **EXEC, **exo)['eq'], rf)
    summ['stress'] = st
    allv = pd.Series({str(g): stats(eq.loc['2004':], rf)['CAGR'] for g, eq in o3['runs'].items()})
    summ['grid_cagr_2004'] = dict(median=allv.median(), p10=allv.quantile(.1), p90=allv.quantile(.9), n=len(allv))
    spy = bench({'SPY': 1}, '2000-01-03')
    yt = pd.DataFrame({'walkforward': yearly(o3['wf']['eq']), 'omega3_risk_walkforward': yearly(o3r['wf']['eq']),
                       'corrected_v22_walkforward': yearly(c22['wf']['eq']), 'core_fixed': yearly(o3['core']['eq']),
                       'SPY': yearly(spy), 'QQQ': yearly(bench({'QQQ': 1}, '2000-01-03'))})
    yt.index = yt.index.year; yt.round(5).to_csv(out / 'calendar_year_returns.csv', index_label='year')
    w = yt.dropna(); summ['walkforward_vs_spy_years'] = dict(beat=int((w.walkforward > w.SPY).sum()), of=len(w), median_gap=float((w.walkforward - w.SPY).median()), mean_gap=float((w.walkforward - w.SPY).mean()))
    sens = {}
    for col in ['walkforward', 'omega3_risk_walkforward', 'corrected_v22_walkforward', 'SPY', 'QQQ']:
        y = yt[col].dropna()
        sens[col] = {'2004-2025': cagr(y.loc[2004:2025]), '2004-2025_ex2008': cagr(y.loc[2004:2025].drop(2008)),
                     '2016-2025': cagr(y.loc[2016:2025]), '2023-2025': cagr(y.loc[2023:2025]),
                     'growth_of_10k_2023_to_latest': float(10000 * (1 + y.loc[2023:]).prod())}
    summ['sensitivity'] = sens
    summ['concentration'] = {'omega3_walkforward': concentration(o3['wf']['trades'], '2023-01-01'),
                             'corrected_v22_walkforward': concentration(c22['wf']['trades'], '2023-01-01')}
    summ['selection_for_next_year'] = {n: books[n]['picks'].iloc[-1].to_dict() for n in books}
    summ['risk_limits'] = {'omega3': LIMITS3, 'corrected_v22': LIMITS_V2}
    # validation suite (Vibe-Trading style)
    n_trials = len(GRID) * len(BOOKS)
    all_sr = [eq.loc['2004':].pct_change().dropna().pipe(lambda r: r.mean() / r.std()) for b in books.values() for eq in b['runs'].values()]
    val = {}
    for name, b in books.items():
        r = b['wf']['eq'].pct_change().dropna()
        hold_pick = max(b['runs'], key=lambda g: score(b['runs'][g].loc[:'2018-12-31']))
        val[name] = dict(deflated_sharpe=V.deflated_sharpe(r, n_trials, all_sr),
                         bootstrap_vs_SPY=V.bootstrap_excess(r, R['SPY'].reindex(r.index).fillna(0)),
                         bootstrap_vs_QQQ=V.bootstrap_excess(r, R['QQQ'].reindex(r.index).fillna(0)),
                         holdout=dict(selected_on='2004-2018 only', params=params(hold_pick),
                                      test_2019_on=V.window_stats(b['runs'][hold_pick], rf, '2019-01-02', None)))
    val['SPY_holdout_2019_on'] = V.window_stats(bench({'SPY': 1}, '2004-01-02'), rf, '2019-01-02', None)
    val['QQQ_holdout_2019_on'] = V.window_stats(bench({'QQQ': 1}, '2004-01-02'), rf, '2019-01-02', None)
    summ['validation'] = val
    # same-window comparison with FinRL-X's published table
    s0, s1 = FINRLX['window']; cmpw = {'FinRL-X published': {k: v for k, v in FINRLX.items() if k != 'window'}}
    cmpw['Soula (same window, our data)'] = {n: V.window_stats(books[n]['wf']['eq'], rf, s0, s1) for n in books}
    cmpw['Soula (same window, our data)']['SPY'] = V.window_stats(spy04, rf, s0, s1)
    cmpw['Soula (same window, our data)']['QQQ'] = V.window_stats(qqq04, rf, s0, s1)
    summ['finrlx_window_comparison'] = cmpw
    (out / 'summary.json').write_text(json.dumps(summ, indent=1, default=lambda x: x if not hasattr(x, 'item') else x.item()))
    man = {p.name: sha(p) for p in sorted(out.glob('*')) if p.name != 'outputs_manifest.json'}
    (out / 'outputs_manifest.json').write_text(json.dumps(man, indent=1))
    keys = ['walkforward_2004', 'omega3_risk_walkforward_2004', 'corrected_v22_walkforward_2004', 'SPY_2004', 'QQQ_2004']
    print(json.dumps({k: {kk: round(vv, 4) for kk, vv in summ[k].items()} for k in keys}, indent=1))
    print(json.dumps({k: summ[k] for k in ['sensitivity', 'concentration', 'selection_for_next_year', 'validation', 'finrlx_window_comparison']}, indent=1, default=str))
if __name__ == '__main__': main()
