"""Analyst scorecard: grade every analyst's views on what happened next.

Method adapted from virattt/ai-hedge-fund (MIT licence), hedge_fund/scorecard/analysts.py:
* Each view is graded at the analyst's own horizon (trading days after the decision close). A view whose
  horizon has not passed yet is pending: counted, not graded.
* Hit rate and slugging use the return IN EXCESS OF SPY, so a bullish analyst in a bull market does not
  score for free. Slugging = average size of right calls / average size of wrong calls.
* IC: on each date, the Spearman rank correlation between convictions and forward returns across the
  assets viewed (at least 3). The mean IC, its spread and t-stat say whether the skill is real or noise.
* Weekly views with longer horizons overlap, so ic_t_non_overlap (dates one horizon apart) is the honest test.
* A view logged after the next session's open (14:30 UTC the next day) is rejected, as in ai/ablation.py.
* Cost: the AI bill per analyst, so skill can be weighed against what it costs.

Usage:
  python3 ai/scorecard.py --data data_live --views ai/views.csv
  python3 ai/scorecard.py --data data --history 2005-01-01      # rules analysts only, weekly, on history
"""
import sys, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from omega.core import load_panel

MIN_PER_DATE = 3


def spearman(x, y):
    if len(x) < MIN_PER_DATE: return None
    rx, ry = pd.Series(x).rank().values, pd.Series(y).rank().values
    dx, dy = rx - rx.mean(), ry - ry.mean(); den = np.sqrt((dx * dx).sum() * (dy * dy).sum())
    return float((dx * dy).sum() / den) if den else None


def score(views, P):
    R = P['R']; px = (1 + R.fillna(0)).cumprod(); idx = px.index; pos = {d: i for i, d in enumerate(idx)}
    v = views.copy(); v['decision_date'] = pd.to_datetime(v['decision_date'])
    deadline = v['decision_date'] + pd.Timedelta(days=1, hours=14, minutes=30)
    v['late'] = pd.to_datetime(v['logged_utc'], utc=True).dt.tz_localize(None) >= deadline
    fwd, exc = [], []
    for _, r in v.iterrows():
        i = pos.get(r['decision_date']); j = None if i is None else i + int(r['horizon_days'])
        if i is None or j >= len(idx) or r['late'] or r['ticker'] not in px:
            fwd.append(np.nan); exc.append(np.nan); continue
        f = px[r['ticker']].iloc[j] / px[r['ticker']].iloc[i] - 1; b = px['SPY'].iloc[j] / px['SPY'].iloc[i] - 1
        fwd.append(f); exc.append(f - b)
    v['fwd'], v['excess'] = fwd, exc
    out = []
    for name, g in v.groupby('analyst'):
        graded = g[g.fwd.notna()]; d = graded[graded.conviction != 0]
        right = (d.conviction > 0) == (d.excess > 0)
        hits, misses = d.excess[right].abs(), d.excess[~right].abs()
        ics = [ic for _, gg in graded.groupby('decision_date') if (ic := spearman(gg.conviction.values, gg.fwd.values)) is not None]
        ic_m = float(np.mean(ics)) if ics else np.nan; ic_s = float(np.std(ics, ddof=1)) if len(ics) > 1 else np.nan
        # weekly views with a 63-day horizon overlap, which overstates a plain t-stat; this one keeps only
        # dates at least one horizon apart (one view in every ceil(horizon / 5) weeks)
        step = max(1, int(np.ceil(int(g.horizon_days.iloc[0]) / 5))); sub = ics[::step]
        t_no = (np.mean(sub) / np.std(sub, ddof=1) * np.sqrt(len(sub))) if len(sub) > 2 and np.std(sub, ddof=1) > 0 else np.nan
        out.append(dict(analyst=name, horizon_days=int(g.horizon_days.iloc[0]), views=len(g), graded=len(graded),
                        pending=int((g.fwd.isna() & ~g.late).sum()), rejected_late=int(g.late.sum()),
                        hit_rate=right.mean() if len(d) else np.nan,
                        slugging=hits.mean() / misses.mean() if len(hits) and len(misses) and misses.mean() > 0 else np.nan,
                        ic_mean=ic_m, ic_t_stat=ic_m / ic_s * np.sqrt(len(ics)) if ic_s and ic_s == ic_s else np.nan,
                        ic_t_non_overlap=t_no, ic_dates=len(ics), ai_cost_usd=float(pd.to_numeric(g.get('ai_cost_usd', 0), errors='coerce').fillna(0).sum())))
    return pd.DataFrame(out)


def history_views(P, start):
    """Weekly views from the rules analysts on history (they use only past data, so this is fair)."""
    from ai.analysts import RULES
    R = P['R'].loc[start:]; wk = R.index.to_series().dt.isocalendar(); key = wk['year'] * 100 + wk['week']
    fridays = R.index[np.r_[key.values[1:] != key.values[:-1], True]]
    rows = []
    for d in fridays:
        for name, (fn, hz) in RULES.items():
            for t, (c, _) in fn(P, d).items():
                rows.append(dict(decision_date=d, logged_utc=d.tz_localize('UTC'), analyst=name, ticker=t, conviction=c, horizon_days=hz, ai_cost_usd=0.0))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data_live'); ap.add_argument('--views', default=str(Path(__file__).parent / 'views.csv'))
    ap.add_argument('--history', help='score the rules analysts weekly from this date instead of reading views'); ap.add_argument('--out')
    a = ap.parse_args(); P = load_panel(a.data)
    views = history_views(P, a.history) if a.history else pd.read_csv(a.views)
    sc = score(views, P)
    print(sc.to_string(index=False, float_format=lambda x: f'{x:.3f}'))
    if a.out: sc.to_csv(a.out, index=False)


if __name__ == '__main__':
    main()
