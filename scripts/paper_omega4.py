"""Omega 4 forward paper account (pre-registered in docs/omega4-preregistration.md). Places no orders.
$10,000 starting Mon Dec 21, 2026: first decision at the Dec 18 close, filled at the Dec 21 open, then weekly
like the live account. Omega 3 (same settings as the live account), SPY and QQQ run on the identical basis.
Usage: python3 scripts/paper_omega4.py --data data_live [--fetch] [--out paper_omega4/]
Prints the current Omega 4 target and paper ticket, and writes daily valuations for every arm."""
import sys, json, argparse, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
from omega.core import load_panel, signals, simulate, ALLOWED, TICKERS, AUX
from omega.risk import apply_limits, LIMITS3
from omega.regime import regime_caps, apply_regime
from omega.bull import bull_gate, apply_bull_core

CAPITAL = 10000.0
FIRST_DECISION = '2026-12-18'   # Friday close before the Dec 21, 2026 start (same day as the live account)
EX = dict(execution='open', reb='W', delay=1, risk=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default=str(ROOT / 'data_live'))
    ap.add_argument('--fetch', action='store_true'); ap.add_argument('--out', default=str(ROOT / 'paper_omega4'))
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.fetch: subprocess.run([sys.executable, str(ROOT / 'scripts' / 'fetch.py'), a.data] + TICKERS + AUX, check=True)
    P = load_panel(a.data); R = P['R']; asof = R.index[-1].date().isoformat()
    p = json.loads((ROOT / 'live_config_omega3.json').read_text())['params']
    vix = pd.read_csv(Path(a.data) / '_VIX.csv', index_col=0, parse_dates=True)['close']
    reg = regime_caps(P, vix); gate = bull_gate(P, reg[0])
    def book(use_bull):
        W = signals(P, p)
        if use_bull: W = apply_bull_core(W, gate)
        return apply_limits(apply_regime(W, reg[0]), P, LIMITS3, ALLOWED)[0]
    arms = {'omega4_paper': book(True), 'omega3_shadow': book(False)}
    for t in ['SPY', 'QQQ']:
        W = pd.DataFrame(0.0, index=R.index, columns=R.columns); W[t] = 1.0; arms[t] = W
    vals = {}
    for n, W in arms.items():
        extra = reg[1] if n.startswith('omega') else None
        eq = simulate(P, W, start=FIRST_DECISION, capital=CAPITAL, gov=False, extra_decide=extra, **EX)['eq']
        vals[n] = eq / eq.iloc[0] * CAPITAL
    V = pd.DataFrame(vals).round(2); V.to_csv(out / 'valuations.csv', index_label='date')
    w4 = arms['omega4_paper'].iloc[-1]; tgt = {k: round(float(v), 4) for k, v in w4.items() if v > 1e-4}
    px = {t: float(pd.read_csv(Path(a.data) / f'{t.replace("^", "_")}.csv', index_col=0)['close'].iloc[-1]) for t in tgt if t != 'CASH'}
    dd = (V / V.cummax() - 1).min().round(4).to_dict()
    rep = dict(signals_asof=asof, bull_gate_on=bool(gate.iloc[-1]), regime_cap=float(reg[0].iloc[-1]), omega4_target=tgt,
               omega3_target={k: round(float(v), 4) for k, v in arms['omega3_shadow'].iloc[-1].items() if v > 1e-4},
               latest_values=V.iloc[-1].to_dict(), worst_drop_since_start=dd,
               opening_ticket_if_first_run=[dict(ticker=t, usd=round(w * CAPITAL, 2), ref_close=px[t]) for t, w in tgt.items() if t != 'CASH'])
    (out / 'latest.json').write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))

if __name__ == '__main__': main()
