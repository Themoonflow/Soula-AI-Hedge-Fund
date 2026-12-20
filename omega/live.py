"""Weekly order ticket from the SAME signal and risk code as the backtest. Places no orders; needs no credentials.
Usage: python3 -m omega.live --data data_live/ --holdings holdings.csv --config live_config.json [--ai ai/decisions.csv] [--fetch]
holdings.csv: ticker,shares   (ticker CASH = dollars; T-bill ETF positions also allowed)
"""
import argparse, csv, json, subprocess, sys, datetime as dt
from pathlib import Path
import pandas as pd
from omega.core import load_panel, signals, RISK, ALLOWED, TICKERS, AUX
ROOT = Path(__file__).resolve().parents[1]
CASH_LIKE = {'CASH', 'SGOV', 'BIL'}
FORBIDDEN_ACCOUNT_WORDS = ('joint',)   # owner rule: never touch the joint account

def apply_ai(target, decisions, asof):
    """AI overlay (experimental arm only): each logged 'exclude' moves that ticker's weight to cash. Never adds risk."""
    t = dict(target); used = []
    for d in decisions:
        if d['action'] == 'exclude' and d['ticker'] in t and d['decision_date'] == asof:
            t['CASH'] = t.get('CASH', 0) + t.pop(d['ticker']); used.append(d)
    return t, used

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(ROOT / 'data_live')); ap.add_argument('--holdings', required=True)
    ap.add_argument('--config', default=str(ROOT / 'live_config.json')); ap.add_argument('--ai'); ap.add_argument('--fetch', action='store_true')
    a = ap.parse_args(); cfg = json.loads(Path(a.config).read_text())
    acct = str(cfg.get('account', '')).lower()
    if not acct or any(w in acct for w in FORBIDDEN_ACCOUNT_WORDS):
        sys.exit(f"STOP: config 'account' is {cfg.get('account')!r}. Soula only trades its own account and never a joint account.")
    if a.fetch: subprocess.run([sys.executable, str(ROOT / 'scripts' / 'fetch.py'), a.data] + TICKERS + AUX, check=True)
    P = load_panel(a.data); asof = P['R'].index[-1].date().isoformat()
    W = signals(P, cfg['params']).iloc[-1]; target = {k: float(v) for k, v in W.items() if v > 1e-4}
    assert target.get('TQQQ', 0) <= RISK['max_tqqq'] + 1e-9, 'risk check failed: TQQQ cap'
    assert set(target) <= ALLOWED, 'risk check failed: ticker outside mandate'
    used = []
    if a.ai:
        dec = list(csv.DictReader(open(a.ai))); target, used = apply_ai(target, dec, asof)
    H = {r['ticker'].upper(): float(r['shares']) for r in csv.DictReader(open(a.holdings))}
    bad = set(H) - ALLOWED - CASH_LIKE
    if bad: sys.exit(f'STOP: holdings outside the mandate: {sorted(bad)}')
    px = {t: float(pd.read_csv(Path(a.data) / f"{t}.csv", index_col=0)['close'].iloc[-1]) for t in H if t not in ('CASH',)}
    val = {t: (H[t] if t == 'CASH' else H[t] * px[t]) for t in H}; V = sum(val.values())
    start, peak = cfg['year_open_value'], max(cfg['peak_value'], V); dd = V / peak - 1
    status = 'OK'
    if V <= RISK['floor'] * start: status = 'FLOOR BREACHED: sell everything to cash; restart only by owner decision'
    elif RISK['prestop'] and V <= RISK['prestop'] * start: status = 'PRE-STOP: sell everything to cash at the next session'
    elif dd <= -RISK['alert_dd']: status = 'ALERT: 15% below peak; notify owner; keep following the rules'
    if status.startswith(('FLOOR', 'PRE')): target = {'CASH': 1.0}
    risky_now = {t: v for t, v in val.items() if t not in CASH_LIKE}
    tgt_usd = {t: w * V for t, w in target.items() if t != 'CASH'}
    change = sum(abs(tgt_usd.get(t, 0) - risky_now.get(t, 0)) for t in set(tgt_usd) | set(risky_now)) / V
    print(f'Soula Team Omega order ticket. Signals as of close {asof}. Config: {cfg["name"]}. Account: {cfg["account"]}')
    print(f'Account ${V:,.2f}; peak ${peak:,.2f}; drawdown {dd:.1%}; year-open ${start:,.2f}. Status: {status}')
    print('Targets:', {t: f'{w:.1%}' for t, w in sorted(target.items(), key=lambda x: -x[1])})
    if used: print('AI exclusions applied (experimental arm):', [(d['ticker'], d['reason']) for d in used])
    orders = []
    if change >= cfg.get('band', 0.10) or not status.startswith(('OK', 'ALERT')):
        for t in sorted(set(tgt_usd) | set(risky_now), key=lambda t: tgt_usd.get(t, 0) - risky_now.get(t, 0)):
            d = tgt_usd.get(t, 0) - risky_now.get(t, 0)
            if abs(d) >= 1: orders.append(dict(side='SELL' if d < 0 else 'BUY', ticker=t, usd=round(abs(d), 2), ref_price=px.get(t) or float(pd.read_csv(Path(a.data) / f"{t}.csv", index_col=0)['close'].iloc[-1])))
    else: print(f'No trade: total change {change:.1%} is under the {cfg.get("band", 0.10):.0%} band.')
    for o in orders: print(f"{o['side']:4s} {o['ticker']:8s} ${o['usd']:>10,.2f}  ~{o['usd']/o['ref_price']:.3f} sh at ref ${o['ref_price']:.2f} (limit order, regular hours, sells first)")
    with open(ROOT / 'ledger_signals.csv', 'a', newline='') as f:
        csv.writer(f).writerow([dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), asof, cfg['name'], round(V, 2), round(peak, 2), round(dd, 4), status, json.dumps({k: round(v, 4) for k, v in target.items()}), json.dumps(orders), json.dumps(used)])
if __name__ == '__main__': main()
