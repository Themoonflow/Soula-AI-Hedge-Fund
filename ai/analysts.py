"""Omega 3 AI analyst desk: named analysts give a dated view on each asset, and every analyst is scored.

Design adapted from virattt/ai-hedge-fund (MIT licence): analysts emit a conviction in [-1, +1] with a
horizon and a written thesis; deterministic code (omega/risk.py) decides what may be traded; every prompt
and response is kept; and every analyst is graded on what happened next (ai/scorecard.py).

Soula keeps its own guardrails:
* Analysts never add risk. In the 2027 experiment their only power is the pre-registered one: exclude a
  rules-picked asset for one week (ai/ablation.py). Views on assets the rules did not pick are scored only.
* Views are point-in-time. The prompt holds only prices and yields up to the decision close, and the file
  ai/views.csv records logged_utc; a view logged after the next session opens is rejected by the scorer.
* Soula trades ETFs and Bitcoin, not single companies, so the analysts are macro and cross-asset roles from
  the Team Omega org chart rather than famous stock pickers. Two are rules (quant) analysts and can be scored
  on history; the LLM analysts can only be scored forward, because a model trained on later text cannot be
  fairly backtested.

Usage (writes rows to ai/views.csv; places no orders):
  python3 ai/analysts.py --data data_live --analysts momentum_scout,regime_sentinel          # rules analysts
  python3 ai/analysts.py --data data_live --analysts macro_strategist,red_team --llm claude   # needs credentials
  python3 ai/analysts.py --data data_live --analysts red_team --llm manual                   # print prompt; paste reply
"""
import sys, csv, json, hashlib, argparse, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from omega.core import load_panel, UNIV

VIEW_FIELDS = ['decision_date', 'logged_utc', 'analyst', 'ticker', 'conviction', 'horizon_days', 'thesis',
               'model', 'prompt_sha256', 'response_sha256', 'ai_cost_usd']


# ---------------------------------------------------------------- rules (quant) analysts: scoreable on history
def momentum_scout(P, asof):
    """Blend momentum (21/63/126/252 sessions), cross-sectionally ranked to [-1, +1]."""
    px = (1 + P['R'][UNIV].loc[:asof].fillna(0)).cumprod()
    m = sum(px.iloc[-1] / px.iloc[-1 - n] - 1 for n in (21, 63, 126, 252)) / 4
    r = m.rank(); conv = (r - r.mean()) / ((len(r) - 1) / 2)
    return {t: (float(conv[t]), f'blend momentum {m[t]:+.1%}') for t in UNIV}


def regime_sentinel(P, asof):
    """Trend state: +1 above a rising 150-session average, -1 below a falling one, else in between."""
    px = (1 + P['R'][UNIV].loc[:asof].fillna(0)).cumprod(); sma = px.rolling(150).mean()
    out = {}
    for t in UNIV:
        above = px[t].iloc[-1] > sma[t].iloc[-1]; rising = sma[t].iloc[-1] > sma[t].iloc[-21]
        c = 1.0 if above and rising else -1.0 if not above and not rising else 0.0
        out[t] = (c, f'{"above" if above else "below"} a {"rising" if rising else "falling"} 150-day average')
    return out


RULES = {'momentum_scout': (momentum_scout, 63), 'regime_sentinel': (regime_sentinel, 63)}

# ---------------------------------------------------------------- LLM analysts: scoreable forward only
PERSONAS = {
    'macro_strategist': (
        'You are the macro strategist on a small, rules-based, long-only ETF fund. You weigh growth, inflation, '
        'interest rates, the dollar and commodity cycles. Judge each asset on the evidence given; say neutral '
        'when the evidence is weak.', 63),
    'red_team': (
        'You are the red-team risk reviewer on a small, rules-based, long-only ETF fund. Your job is to find '
        'the assets whose recent strength is most likely to reverse, and to say so plainly. You are not paid '
        'for being negative: when you see no specific risk, say neutral.', 21),
}
ASSET_NAMES = {'SPY': 'US large caps', 'QQQ': 'Nasdaq-100', 'IWM': 'US small caps', 'EFA': 'developed ex-US equities',
               'EEM': 'emerging-market equities', 'GLD': 'gold', 'TLT': '20+ year Treasuries', 'IEF': '7-10 year Treasuries',
               'DBC': 'broad commodities', 'BTC-USD': 'Bitcoin', 'XLU': 'US utilities', 'XLE': 'US energy'}


def features(P, asof):
    """Point-in-time facts for the prompt: data up to and including the decision close only."""
    R = P['R'].loc[:asof]; px = (1 + R[UNIV].fillna(0)).cumprod(); rows = []
    for t in UNIV:
        p = px[t]
        rows.append(dict(ticker=t, asset=ASSET_NAMES[t], ret_1m=p.iloc[-1] / p.iloc[-22] - 1, ret_3m=p.iloc[-1] / p.iloc[-64] - 1,
                         ret_12m=p.iloc[-1] / p.iloc[-253] - 1, vol_3m=R[t].iloc[-63:].std() * np.sqrt(252),
                         from_12m_high=p.iloc[-1] / p.iloc[-253:].max() - 1))
    f = pd.DataFrame(rows).set_index('ticker')
    tbill = float(P['rf'].loc[:asof].iloc[-1] * 252)
    return f, tbill


def build_prompt(name, P, asof):
    system, horizon = PERSONAS[name]
    f, tbill = features(P, asof)
    table = f.to_string(float_format=lambda x: f'{x:+.1%}')
    user = (f'Decision date: {asof} (after the close). 3-month T-bill yield: {tbill:.2%}.\n'
            f'Facts per asset (returns are total returns):\n{table}\n\n'
            f'For EACH ticker give a conviction from -1 (expect clear underperformance of T-bills over the next '
            f'{horizon} trading days) to +1 (clear outperformance), and a one-sentence thesis. '
            'Reply with JSON only: {"views": [{"ticker": "...", "conviction": 0.0, "thesis": "..."}]}')
    return system, user, horizon


def call_claude(system, user, model):
    """One Messages API call. Credentials: `ant auth login`, or set ANTHROPIC_API_KEY."""
    import anthropic
    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=model, max_tokens=16000, system=system, messages=[{'role': 'user', 'content': user}],
        output_config={'effort': 'medium'}, betas=['server-side-fallback-2026-07-01'], fallbacks='default')
    if resp.stop_reason == 'refusal':
        raise RuntimeError(f'model declined: {getattr(resp.stop_details, "category", None)}')
    text = ''.join(b.text for b in resp.content if b.type == 'text')
    u = resp.usage   # Claude Opus 5.5 list price: $4 / $20 per million input / output tokens
    cost = (u.input_tokens * 4 + u.output_tokens * 20) / 1e6
    return text, cost, resp.model


def parse_views(text):
    s = text[text.index('{'): text.rindex('}') + 1]
    out = {}
    for v in json.loads(s)['views']:
        t = str(v['ticker']).upper()
        if t in UNIV:
            out[t] = (float(np.clip(float(v['conviction']), -1, 1)), str(v.get('thesis', ''))[:300])
    return out


def sha(x): return hashlib.sha256(x.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data_live'); ap.add_argument('--analysts', default='momentum_scout,regime_sentinel')
    ap.add_argument('--asof', help='decision close (default: last close in the data)'); ap.add_argument('--out', default=str(Path(__file__).parent / 'views.csv'))
    ap.add_argument('--llm', choices=['claude', 'manual'], default='manual'); ap.add_argument('--model', default='claude-opus-5-5')
    a = ap.parse_args()
    P = load_panel(a.data); asof = a.asof or P['R'].index[-1].date().isoformat()
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'); rows = []
    for name in a.analysts.split(','):
        if name in RULES:
            fn, hz = RULES[name]; views = fn(P, asof); model, ph, rh, cost = 'rules', '', '', 0.0
        elif name in PERSONAS:
            system, user, hz = build_prompt(name, P, asof)
            if a.llm == 'claude': text, cost, model = call_claude(system, user, a.model)
            else:
                print(f'--- {name} system prompt ---\n{system}\n--- user prompt ---\n{user}\n--- paste the JSON reply, then Ctrl-D ---')
                text, cost, model = sys.stdin.read(), 0.0, 'manual'
            views = parse_views(text); ph, rh = sha(system + '\n' + user), sha(text)
        else:
            sys.exit(f'unknown analyst {name}')
        for t, (c, th) in views.items():
            rows.append(dict(decision_date=asof, logged_utc=now, analyst=name, ticker=t, conviction=round(c, 4), horizon_days=hz,
                             thesis=th, model=model, prompt_sha256=ph, response_sha256=rh, ai_cost_usd=round(cost / max(len(views), 1), 6)))
    new = not Path(a.out).exists()
    with open(a.out, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=VIEW_FIELDS)
        if new: w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} views for {asof} appended to {a.out}')


if __name__ == '__main__':
    main()
