"""Measure the AI layer's contribution: rules-only arm vs rules+AI arm on identical data, costs and risk rules.
The AI may only EXCLUDE an asset the rules picked for one week (its weight goes to T-bills). It can never add risk.
A decision counts only if logged before the next session opens (logged_utc < decision_date + 1 day 14:30 UTC).
Usage: python3 ai/ablation.py --data data/ --decisions ai/decisions.csv --start 2027-01-01"""
import sys, csv, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from omega.core import load_panel, signals, simulate, CORE, ALLOWED
from omega.risk import apply_limits, LIMITS3, LIMITS_V2
from omega.regime import regime_caps, apply_regime
import json

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); ap.add_argument('--decisions', required=True)
    ap.add_argument('--start', default='2027-01-01'); ap.add_argument('--config')
    a = ap.parse_args(); cfg = json.loads(Path(a.config).read_text()) if a.config else {'params': CORE}; p = cfg['params']
    lim = {'v2': LIMITS_V2, 'omega3': LIMITS3}[cfg.get('risk_limits', 'v2')]
    P = load_panel(a.data); W = signals(P, p); ex = None
    if cfg.get('regime'):
        reg = regime_caps(P, pd.read_csv(Path(a.data) / '_VIX.csv', index_col=0, parse_dates=True)['close']); W = apply_regime(W, reg[0]); ex = reg[1]
    W, _ = apply_limits(W, P, lim, ALLOWED); Wai = W.copy()   # same risk engine as live
    dec = list(csv.DictReader(open(a.decisions))); valid, late = [], []
    for d in dec:
        dd = pd.Timestamp(d['decision_date']); deadline = dd + pd.Timedelta(days=1, hours=14, minutes=30)
        (valid if pd.Timestamp(d['logged_utc']).tz_localize(None) < deadline else late).append(d)
    for d in valid:
        dd = pd.Timestamp(d['decision_date'])
        if d['action'] == 'exclude' and dd in Wai.index and Wai.at[dd, d['ticker']] > 0:
            Wai.at[dd, 'CASH'] += Wai.at[dd, d['ticker']]; Wai.at[dd, d['ticker']] = 0.0
    kw = dict(start=a.start, execution='open', reb='W', risk=True, gov=bool(p.get('gov', False)), extra_decide=ex)
    base, ai = simulate(P, W, **kw)['eq'], simulate(P, Wai, **kw)['eq']
    bill = sum(float(d.get('ai_cost_usd') or 0) for d in dec)
    gross = ai.iloc[-1] - base.iloc[-1]
    print(f'Period {base.index[0].date()} to {base.index[-1].date()}  decisions: {len(dec)} ({len(late)} rejected as late)')
    print(f'Rules-only ${base.iloc[-1]:,.2f}   Rules+AI ${ai.iloc[-1]:,.2f}   gross AI effect ${gross:+,.2f}   AI bills ${bill:,.2f}   net ${gross - bill:+,.2f}')
if __name__ == '__main__': main()
