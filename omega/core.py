"""Soula Team Omega 3 core: one module for data panel, signals, risk rules and simulation.
Used by the backtest (scripts/run_all.py) and the live order ticket (omega/live.py), so both apply identical rules."""
import numpy as np, pandas as pd
from pathlib import Path

TICKERS = ['SPY','QQQ','IWM','EFA','EEM','GLD','TLT','IEF','SHY','DBC','BTC-USD','TQQQ','UPRO','SH','PSQ','SQQQ','XLK','XLU','XLE','UUP','SMH']
AUX = ['^IRX','^TYX','^TNX','^FVX','GC=F','^VIX']   # ^VIX: Omega 3 regime overlay
UNIV = ['SPY','QQQ','IWM','EFA','EEM','GLD','TLT','IEF','DBC','BTC-USD','XLU','XLE']
CRYPTO = {'BTC-USD'}
COST = {'BTC-USD':0.0050,'TQQQ':0.0005,'UPRO':0.0005,'SQQQ':0.0005,'SH':0.0004,'PSQ':0.0004,'DBC':0.0005,'EEM':0.0003,'UUP':0.0004,'CASH':0.0}
DEFAULT_COST = 0.0002          # per side, spread + slippage estimate; commission-free broker
CORE = dict(sma=200, lb=126, k=2, a_lev=0.30, vt=0.40, short=0.0, btc_cap=0.30, gov=False)
# prestop=None: no early sell (owner decision, Dec 20 2026). The only forced exit is the floor (40% max loss).
RISK = dict(alert_dd=0.15, prestop=None, floor=0.60, max_tqqq=0.30)
def stop_level(): return RISK['prestop'] if RISK['prestop'] else RISK['floor']
ALLOWED = set(UNIV) | {'TQQQ','SH','CASH'}

def fname(t): return t.replace('^','_') + '.csv'

def load_panel(data_dir, start='1998-01-01'):
    """Daily total-return panel. Returns dict with R (close-to-close), RO (prev close->open), RI (open->close), rf."""
    D = Path(data_dir)
    ld = lambda t: pd.read_csv(D/fname(t), index_col=0, parse_dates=True)
    spy = ld('SPY'); cal = spy.index[spy.index >= start]
    adj, opn = {}, {}
    for t in TICKERS:
        d = ld(t)
        if t in CRYPTO:
            # 7-day asset. Omega 3 fix: the fill price on exchange day t is Yahoo's daily open for calendar day t
            # (00:00 UTC, i.e. the prior evening in New York). Weekend moves therefore land in the overnight
            # return before Monday's fill, not in the return earned after it. v2.x used the previous exchange
            # day's close as Monday's open, which credited Monday buyers with the weekend move.
            full = d['adj'].reindex(cal.union(d.index)).ffill(); a = full.reindex(cal)
            o = (d['open'] * d['adj'] / d['close']).reindex(cal)
            o = o.where(o.notna(), full.shift(1).reindex(cal))
        else:
            a = d['adj'].reindex(cal); o = (d['open'] * d['adj'] / d['close']).reindex(cal)
        adj[t], opn[t] = a, o
    A = pd.DataFrame(adj); O = pd.DataFrame(opn)
    irx = ld('^IRX')['close'].reindex(cal).ffill() / 100
    rf = (irx / 252).fillna(0)
    R = A.pct_change(fill_method=None)
    RO = O / A.shift(1) - 1; RI = A / O - 1
    # rebuilt series for periods before a fund existed (flagged in SYN)
    def yret(sym, dur):
        y = ld(sym)['close'].reindex(cal).ffill() / 100; dy = y.diff()
        return y.shift(1) / 252 - dur * dy + 0.5 * dur * dur * dy * dy
    q, s = R['QQQ'], R['SPY']
    syn = {'TLT': yret('^TYX', 16.5), 'IEF': yret('^TNX', 7.5),
           'SHY': irx.shift(1) / 252 - 1.9 * irx.diff() * 0.5,
           'GLD': ld('GC=F')['close'].reindex(cal).ffill().pct_change(fill_method=None) - 0.004 / 252,
           'TQQQ': 3 * q - 2 * rf - (0.0095 + 0.013) / 252, 'UPRO': 3 * s - 2 * rf - (0.0091 + 0.013) / 252,
           'SH': -s + rf - 0.0089 / 252, 'PSQ': -q + rf - 0.0095 / 252, 'SQQQ': -3 * q + 4 * rf - 0.0095 / 252}
    SYN = pd.DataFrame(False, index=cal, columns=R.columns)
    for k, v in syn.items():
        m = R[k].isna() & v.notna(); SYN.loc[m, k] = True
        R[k] = R[k].fillna(v)
    # where no open is available (rebuilt or missing), treat whole day as intraday
    RO = RO.where(~SYN & RO.notna(), 0.0); RI = ((1 + R) / (1 + RO) - 1).where(R.notna())
    R['CASH'] = rf; RO['CASH'] = 0.0; RI['CASH'] = rf; SYN['CASH'] = False
    keep = R.index >= '1999-01-01'
    return dict(R=R[keep], RO=RO[keep], RI=RI[keep], rf=rf[keep], SYN=SYN[keep])

def cap_weight(iw, col, cap):
    """Cap one column of row-normalised sleeve weights. The excess goes pro rata to the other picks; with no
    other pick it is left unallocated (the caller sends it to T-bills). Omega 3 fix: v2.x clipped and then
    renormalised, which pushed the capped weight back above the cap (e.g. 35.6% Bitcoin on 2016-12-05)."""
    iw = iw.copy(); x = iw[col]; ex = (x - cap).clip(lower=0)
    others = iw.drop(columns=col); osum = others.sum(axis=1)
    scale = ((osum + ex) / osum.replace(0, np.nan)).fillna(1.0)
    iw[others.columns] = others.mul(scale, axis=0); iw[col] = x.clip(upper=cap)
    return iw

def signals(panel, p):
    """Target weights decided at each close (row t uses data up to and including t)."""
    R = panel['R']; rf = panel['rf']
    P = (1 + R.fillna(0)).cumprod()
    avail = R.notna().rolling(260).sum() >= 255
    sma = lambda x, n: x.rolling(n).mean()
    rvol = lambda a, n=20: R[a].rolling(n).std() * np.sqrt(252)
    def mom(a, lb):
        if lb == 'blend': return sum(P[a].pct_change(n) for n in (21, 63, 126, 252)) / 4
        return P[a].pct_change(lb)
    W = pd.DataFrame(0.0, index=R.index, columns=R.columns)
    q, s = P['QQQ'], P['SPY']
    on_q, on_s = q > sma(q, p['sma']), s > sma(s, p['sma'])
    lev = (p['vt'] / (3 * rvol('QQQ'))).clip(upper=1.0).where(on_q, 0) * p['a_lev']
    W['TQQQ'] = lev
    M = pd.DataFrame({a: mom(a, p['lb']) for a in UNIV}).where(avail[UNIV])
    V = pd.DataFrame({a: rvol(a, 60) for a in UNIV})
    pick = (M.rank(axis=1, ascending=False) <= p['k']) & (M > 0)
    iv = (1 / V).where(pick).fillna(0); iw = iv.div(iv.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    iw = cap_weight(iw, 'BTC-USD', p['btc_cap'])
    for a in UNIV: W[a] = iw[a] * (1 - lev)
    if p.get('short', 0) > 0:
        down = (~on_s) & (sma(s, 50) < sma(s, 200)) & (mom('SPY', 63) < 0)
        W['SH'] = p['short'] * down; W[UNIV] = W[UNIV].mul(1 - W['SH'], axis=0)
    W['CASH'] = 1 - W.drop(columns='CASH').sum(axis=1)
    return W.fillna(0)

def cost_of(a): return COST.get(a, DEFAULT_COST)

def simulate(panel, W, start='2000-01-03', end=None, capital=10000.0, reb='W', band=0.10, execution='close',
             risk=True, gov=False, cost_mult=1.0, delay=1, log=False, extra_decide=None):
    """reb='W': decide at the last close of each week (normally Friday); an int N = every N sessions.
    execution='close': decide at close t, trade at close t+delay. 'open': trade at the open of t+delay.
    Risk rules (mandate year = calendar year): pre-stop at 70% and floor at 60% of the year's opening value,
    checked at each close; breach -> liquidate at the next session, stay in T-bills to year end.
    Alert at 15% below running peak (logged only). Optional drawdown governor: gov may be a bool, or a boolean
    Series indexed by date (Omega 3 fix: the stitched walk-forward run applies each year's selected governor)."""
    R, RO, RI = panel['R'], panel['RO'], panel['RI']
    idx = R.loc[start:end].index
    cols = list(R.columns); ci = cols.index('CASH')
    Rr, ROr, RIr = (x.loc[idx].fillna(0).values for x in (R, RO, RI))
    Wt = W.reindex(idx).fillna(0).values
    govv = (gov.reindex(idx).fillna(False).astype(bool).values if isinstance(gov, pd.Series)
            else np.full(len(idx), bool(gov)))
    c = np.array([cost_of(a) for a in cols]) * cost_mult
    n = len(idx); eq = np.empty(n); w = np.zeros(len(cols)); w[ci] = 1
    wk = idx.to_series().dt.isocalendar()
    wkkey = (wk['year'] * 100 + wk['week']).values
    decide = np.r_[wkkey[1:] != wkkey[:-1], True] if reb == 'W' else (np.arange(n) % reb == 0)   # last session of each week
    if extra_decide is not None:   # Omega 3 regime overlay: fast risk-off can add mid-week decisions
        decide = decide | extra_decide.reindex(idx).fillna(False).astype(bool).values
    e = capital; peak = capital; ybase = capital; stopped = False; pend_stop = False; mult = 1.0
    tc = 0.0; turn = 0.0; trades = []; vals = []; wts = []; alert_on = False; events = []
    def trade(t, when, reason, i):
        nonlocal e, w, tc, turn
        d = np.abs(t - w); d[ci] = 0
        ct = (d * c).sum(); cost_usd = ct * e
        if log:
            for j in np.nonzero(d > 1e-9)[0]:
                trades.append(dict(date=idx[i].date().isoformat(), when=when, ticker=cols[j], side='BUY' if t[j] > w[j] else 'SELL',
                                   weight_before=round(w[j], 6), weight_after=round(t[j], 6), notional_usd=round(d[j] * e, 2),
                                   cost_usd=round(d[j] * c[j] * e, 2), reason=reason))
        e *= (1 - ct); tc += cost_usd; turn += d.sum() / 2; w = t.copy()
    for i in range(n):
        d0 = idx[i]
        if i > 0 and d0.year != idx[i - 1].year:
            ybase = e; stopped = False; pend_stop = False
        # what to trade today, decided at an earlier close
        tgt = None; reason = None
        if pend_stop:
            tgt = np.zeros(len(cols)); tgt[ci] = 1; reason = 'risk-stop'; pend_stop = False; stopped = True
        elif not stopped and i >= delay and decide[i - delay]:
            t = Wt[i - delay].copy()
            if govv[i]: t[np.arange(len(cols)) != ci] *= mult; t[ci] = 1 - (t.sum() - t[ci])
            dd_ = np.abs(t - w); dd_[ci] = 0
            if dd_.sum() > band: tgt = t; reason = 'rebalance'
        if execution == 'open':
            g = w * (1 + ROr[i]); e *= g.sum(); w = g / g.sum()
            if tgt is not None: trade(tgt, 'open', reason, i)
            g = w * (1 + RIr[i]); e *= g.sum(); w = g / g.sum()
        else:
            g = w * (1 + Rr[i]); e *= g.sum(); w = g / g.sum()
            if tgt is not None: trade(tgt, 'close', reason, i)
        peak = max(peak, e); dd = e / peak - 1
        if govv.any():
            if dd < -0.15: mult = 0.5
            elif dd > -0.08: mult = 1.0
        if risk and not stopped and not pend_stop and e <= stop_level() * ybase:
            pend_stop = True; events.append(dict(date=d0.date().isoformat(), event='pre-stop' if e > RISK['floor'] * ybase else 'floor', equity_usd=round(e, 2)))
        if dd <= -RISK['alert_dd'] and not alert_on:
            alert_on = True; events.append(dict(date=d0.date().isoformat(), event='alert-15pct', equity_usd=round(e, 2)))
        if dd > -0.10: alert_on = False
        eq[i] = e
        if log:
            vals.append(dict(date=d0.date().isoformat(), equity_usd=round(e, 2), peak_usd=round(peak, 2), drawdown=round(dd, 5),
                             year_open_usd=round(ybase, 2), status='stopped' if stopped else ('stop-pending' if pend_stop else 'active')))
            wts.append(w.copy())
    out = dict(eq=pd.Series(eq, idx), cost_usd=tc, turnover=turn, events=events)
    if log:
        out['valuations'] = pd.DataFrame(vals); out['trades'] = pd.DataFrame(trades)
        out['weights'] = pd.DataFrame(np.round(wts, 6), index=idx, columns=cols)
    return out

def stats(eq, rf):
    r = eq.pct_change().dropna(); yrs = len(r) / 252
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    ex = r - rf.reindex(r.index)
    sh = ex.mean() / ex.std() * np.sqrt(252); so = ex.mean() / np.sqrt((ex.clip(upper=0) ** 2).mean()) * np.sqrt(252)
    mdd = (eq / eq.cummax() - 1).min(); m = eq.resample('ME').last().pct_change().dropna()
    return dict(CAGR=cagr, Sharpe=sh, Sortino=so, MaxDD=mdd, Calmar=cagr / abs(mdd), MonthWin=(m > 0).mean(), Vol=r.std() * np.sqrt(252))
