"""Soula weekly routine: kill switch -> ledger -> holdings -> reconcile -> order ticket -> paper arms -> journal.
Places no orders and needs no credentials. Run after the decision close (Friday, or Thursday in holiday weeks):

  python3 scripts/weekly.py --data data_live --fetch --broker broker_positions.csv [--ai ai/decisions.csv]

Omega 3 order of operations (adopted after the Dec 20, 2026 outside review): the kill switch is checked first,
and the ledger must reconcile to the broker to $0.01 BEFORE any ticket is produced. v2.2 printed the ticket and
only then stopped on a mismatch. --broker is required; --no-broker is accepted only while the ledger is empty.
Every run is appended to the hash-chained journal ledger/journal.jsonl (see omega/control.py).

ledger/fills.csv        date,ticker,side,shares,price,fees,note        (one row per fill; side BUY or SELL)
ledger/cash_flows.csv   date,amount_usd,note                           (deposits positive, withdrawals negative)
broker_positions.csv    ticker,shares   (ticker CASH = dollars)        (copied from the Soula Agentic account only)
"""
import argparse, csv, json, subprocess, sys, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from omega.core import load_panel, signals, simulate, CORE, TICKERS, AUX, ALLOWED
from omega.risk import apply_limits, LIMITS3, LIMITS_V2
from omega.regime import regime_caps, apply_regime
from omega import control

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
    """The 2027 experiment's rule-based paper arms, all from the same capital on the same first session
    (see docs/experiment-2027.md). Arm D (rules + AI exclusions) is valued by ai/ablation.py; arm E (an
    external AI stock-picking fund) is recorded by hand in ledger/external_arms.csv."""
    import pandas as pd
    P = load_panel(data); cap = float(cfg['year_open_value']); asof = P['R'].index[-1].date().isoformat()
    names = ['A_SPY', 'B_QQQ', 'C_rules_corrected', 'F_omega3', 'core_fixed']
    if P['R'].index[-1] < pd.Timestamp(start):
        return asof, {n: cap for n in names}
    out = {}
    for n, t in [('A_SPY', 'SPY'), ('B_QQQ', 'QQQ')]:
        r = P['R'][t].loc[start:].fillna(0); out[n] = round(cap * float((1 + r).prod()), 2)
    o3 = json.loads((ROOT / 'live_config_omega3.json').read_text())
    v22 = json.loads((ROOT / 'live_config_v22.json').read_text())
    vix = pd.read_csv(Path(data) / '_VIX.csv', index_col=0, parse_dates=True)['close']; reg = regime_caps(P, vix)
    for n, p, lim, rg in [('C_rules_corrected', v22['params'], LIMITS_V2, False), ('F_omega3', o3['params'], LIMITS3, o3.get('regime', False)),
                          ('core_fixed', CORE, LIMITS_V2, False)]:
        W = signals(P, p); W = apply_regime(W, reg[0]) if rg else W
        W, _ = apply_limits(W, P, lim, ALLOWED)
        o = simulate(P, W, start=start, capital=cap, gov=p.get('gov', False), execution='open', reb='W', delay=1, risk=True,
                     extra_decide=reg[1] if rg else None)
        out[n] = round(float(o['eq'].iloc[-1]), 2)
    return asof, out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(ROOT / 'data_live')); ap.add_argument('--config', default=str(ROOT / 'live_config.json'))
    ap.add_argument('--broker'); ap.add_argument('--no-broker', action='store_true', help='first run only: ledger must be empty')
    ap.add_argument('--ai'); ap.add_argument('--fetch', action='store_true'); ap.add_argument('--paper-start', default=LIVE_START)
    a = ap.parse_args(); cfg = json.loads(Path(a.config).read_text()); LEDGER.mkdir(exist_ok=True)
    h = control.halted(LEDGER)
    if h: sys.exit(f'STOP: kill switch is set ({h}). No ticket. Owner clears it with: python3 -m omega.control resume')
    try: control.verify(LEDGER)
    except ValueError as e: sys.exit(f'STOP: {e}. No ticket until the journal is restored.')
    if a.fetch: subprocess.run([sys.executable, str(ROOT / 'scripts' / 'fetch.py'), a.data] + TICKERS + AUX, check=True)

    sh, cash = holdings_from_ledger()
    empty = not sh and cash == 0
    if empty: cash = float(cfg['year_open_value']); print('Ledger empty: using year-open cash', cash)
    if a.broker: issues = reconcile(sh, cash, a.broker)
    elif a.no_broker and empty: issues = []
    else: sys.exit('STOP: --broker is required once the ledger has entries. Export the Soula account positions first.')
    print('Reconcile:', 'OK to $0.01' if not issues else issues)
    if issues:
        control.append(dict(kind='weekly', status='STOP reconcile', reconcile=issues), LEDGER)
        sys.exit('STOP: ledger and broker disagree; no ticket produced. Fix the ledger, then rerun.')
    hold = LEDGER / 'holdings.csv'
    with open(hold, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['ticker', 'shares']); w.writerow(['CASH', cash]); [w.writerow([t, q]) for t, q in sorted(sh.items())]

    cmd = [sys.executable, '-m', 'omega.live', '--data', a.data, '--holdings', str(hold), '--config', a.config] + (['--ai', a.ai] if a.ai else [])
    ticket = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print(ticket.stdout, ticket.stderr, sep='')
    if ticket.returncode:
        control.append(dict(kind='weekly', status='STOP ticket failed', error=ticket.stderr.strip()[-500:]), LEDGER)
        sys.exit('STOP: ticket failed; place no orders')

    asof, arms = paper_arms(a.data, cfg, a.paper_start)
    print('Paper arms (from $%s on %s):' % (f"{cfg['year_open_value']:,.0f}", a.paper_start), arms)
    rec = control.append(dict(kind='weekly', status='OK', signals_asof=asof, config=cfg['name'], reconcile='OK',
                              ticket=ticket.stdout.strip().splitlines(), paper_arms=arms), LEDGER)
    print('Journal record', rec['hash'][:12], 'chained to', (rec['prev_hash'] or 'genesis')[:12])

if __name__ == '__main__': main()
