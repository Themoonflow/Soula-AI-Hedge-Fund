"""Soula weekly routine: ledger -> holdings -> reconcile -> order ticket -> paper arms -> weekly log.
Places no orders and needs no credentials. Run after the decision close (Friday, or Thursday in holiday weeks):

  python3 scripts/weekly.py --data data_live --fetch [--broker broker_positions.csv] [--ai ai/decisions.csv]

ledger/fills.csv        date,ticker,side,shares,price,fees,note        (one row per fill; side BUY or SELL)
ledger/cash_flows.csv   date,amount_usd,note                           (deposits positive, withdrawals negative)
broker_positions.csv    ticker,shares   (ticker CASH = dollars)        (copied from the Soula Agentic account only)
"""
import argparse, csv, json, subprocess, sys, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from omega.core import load_panel, signals, simulate, CORE, TICKERS, AUX

LEDGER = ROOT / 'ledger'
LIVE_START = '2026-12-21'     # first live session; paper arms start the same day with the same capital

def rows(p):
    p = Path(p)
    return list(csv.DictReader(open(p))) if p.exists() else []

def holdings_from_ledger():
    cash = sum(float(r['amount_usd']) for r in rows(LEDGER / 'cash_flows.csv')); sh = {}
    for r in rows(LEDGER / 'fills.csv'):
        q, px, fee = float(r['shares']), float(r['price']), float(r.get('fees') or 0)
        s = 1 if r['side'].upper() == 'BUY' else -1
        sh[r['ticker'].upper()] = sh.get(r['ticker'].upper(), 0) + s * q
        cash -= s * q * px + fee
    sh = {t: q for t, q in sh.items() if abs(q) > 1e-9}
    if min(sh.values(), default=0) < 0: sys.exit(f'STOP: ledger shows a short position {sh}; check fills.csv')
    return sh, round(cash, 2)

def reconcile(sh, cash, broker):
    b = {r['ticker'].upper(): float(r['shares']) for r in rows(broker)}
    bad = [f'{t}: ledger {sh.get(t, 0):.6f} vs broker {b.get(t, 0):.6f}' for t in set(sh) | (set(b) - {'CASH'}) if abs(sh.get(t, 0) - b.get(t, 0)) > 1e-6]
    if abs(cash - b.get('CASH', 0)) > 0.01: bad.append(f'CASH: ledger {cash:.2f} vs broker {b.get("CASH", 0):.2f}')
    return bad

def paper_arms(data, cfg, start):
    P = load_panel(data); out = {}
    if P['R'].index[-1] < __import__('pandas').Timestamp(start):
        return P['R'].index[-1].date().isoformat(), {'rules_walkforward': float(cfg['year_open_value']), 'core_fixed': float(cfg['year_open_value'])}
    for name, p in [('rules_walkforward', cfg['params']), ('core_fixed', CORE)]:
        o = simulate(P, signals(P, p), start=start, capital=float(cfg['year_open_value']), gov=p.get('gov', False), execution='open', reb='W', delay=1, risk=True)
        out[name] = round(float(o['eq'].iloc[-1]), 2)
    return P['R'].index[-1].date().isoformat(), out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(ROOT / 'data_live')); ap.add_argument('--config', default=str(ROOT / 'live_config.json'))
    ap.add_argument('--broker'); ap.add_argument('--ai'); ap.add_argument('--fetch', action='store_true'); ap.add_argument('--paper-start', default=LIVE_START)
    a = ap.parse_args(); cfg = json.loads(Path(a.config).read_text()); LEDGER.mkdir(exist_ok=True)
    if a.fetch: subprocess.run([sys.executable, str(ROOT / 'scripts' / 'fetch.py'), a.data] + TICKERS + AUX, check=True)

    sh, cash = holdings_from_ledger()
    if not sh and cash == 0: cash = float(cfg['year_open_value']); print('Ledger empty: using year-open cash', cash)
    issues = reconcile(sh, cash, a.broker) if a.broker else ['no broker positions given (reconcile skipped)']
    hold = LEDGER / 'holdings.csv'
    with open(hold, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['ticker', 'shares']); w.writerow(['CASH', cash]); [w.writerow([t, q]) for t, q in sorted(sh.items())]
    print('Reconcile:', 'OK to $0.01' if not issues else issues)

    cmd = [sys.executable, '-m', 'omega.live', '--data', a.data, '--holdings', str(hold), '--config', a.config] + (['--ai', a.ai] if a.ai else [])
    ticket = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print(ticket.stdout, ticket.stderr, sep='')
    if ticket.returncode: sys.exit('STOP: ticket failed; place no orders')

    asof, arms = paper_arms(a.data, cfg, a.paper_start)
    print('Paper arms (from $%s on %s):' % (f"{cfg['year_open_value']:,.0f}", a.paper_start), arms)
    log = LEDGER / 'weekly_log.csv'; new = not log.exists()
    with open(log, 'a', newline='') as f:
        w = csv.writer(f)
        if new: w.writerow(['run_utc', 'signals_asof', 'reconcile', 'ticket', 'paper_arms'])
        w.writerow([dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), asof, 'OK' if not issues else '; '.join(issues),
                    ticket.stdout.strip().replace('\n', ' | '), json.dumps(arms)])
    if issues and a.broker: sys.exit('STOP: ledger and broker disagree; fix before trading')

if __name__ == '__main__': main()
