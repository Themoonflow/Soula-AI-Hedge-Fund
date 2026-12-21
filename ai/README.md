# Measuring the AI contribution

**Today the AI contributes nothing measurable to Omega's results.** Every historical trade comes from fixed rules. Large language models cannot be fairly backtested on past markets, because they were trained on text describing what happened afterwards. So AI value is measured forward, in 2027, and every AI analyst must earn its place on a public scorecard.

## The analyst desk (Omega 3)

`ai/analysts.py` gives each analyst the same job: for each of the 12 rotation assets, a conviction from -1 to +1 over its horizon, with a one-sentence thesis. Views go to `ai/views.csv` with the time they were logged and SHA-256 hashes of the exact prompt and response.

| Analyst | Kind | Horizon | Scoreable on history? |
| --- | --- | ---: | --- |
| `momentum_scout` | rules: blend momentum rank | 63 days | yes |
| `regime_sentinel` | rules: price vs a rising/falling 150-day average | 63 days | yes |
| `macro_strategist` | LLM (Claude by default) | 63 days | forward only |
| `red_team` | LLM, looks for reversals | 21 days | forward only |

Soula trades ETFs and Bitcoin, so the analysts are macro and cross-asset roles from the Team Omega org chart, not famous stock pickers. The prompt contains only prices and yields up to the decision close.

`ai/scorecard.py` grades each analyst on hit rate and slugging **versus SPY** and on rank IC across assets, at its own horizon. Rules analysts, weekly 2005 to Dec 2026 (`outputs/rules_analyst_scorecard_2005.csv`):

| Analyst | Hit rate vs SPY | Slugging | Mean IC | IC t-stat, non-overlapping dates |
| --- | ---: | ---: | ---: | ---: |
| momentum_scout | 51.8% | 1.28 | 0.092 | 1.53 |
| regime_sentinel | 47.1% | 1.46 | 0.085 | 2.06 |

These are the bar an LLM analyst has to clear. A plain t-stat on weekly 63-day views overlaps and would show about 7; the non-overlapping one is the honest number.

## The 2027 ablation (pre-registered)

| Arm | What it does |
| --- | --- |
| Rules only (C) | Omega's rules, unchanged. The control. |
| Rules + AI (D) | Same rules. The AI may exclude one picked asset for one week, with a written reason and dated public evidence. The excluded weight goes to T-bills. The AI can never add an asset or increase risk. |

1. Each exclusion is logged in `decisions.csv` (template provided) before the next session opens. Late entries are rejected automatically.
2. Both arms use identical prices, costs, execution, risk engine and risk rules (`omega/core.py`, `omega/risk.py`).
3. `ablation.py --config <live config>` reports both ending values, the gross AI effect, the AI bills and the net effect in dollars.
4. The AI is credited only if the net effect is positive after its bills. Results are reported at 30, 90, 180 and 365 days, including the losing ones.

See `docs/experiment-2027.md` for all six arms.

## Running the LLM analysts

`python3 ai/analysts.py --data data_live --analysts macro_strategist,red_team --llm claude` calls Claude (model `claude-opus-5-5` by default; change with `--model`). Credentials: `ant auth login`, or set `ANTHROPIC_API_KEY`. Without credentials, `--llm manual` prints the prompt so any assistant's reply can be pasted in. The Anthropic SDK is optional (`pip install anthropic`); nothing else in Soula needs it.
