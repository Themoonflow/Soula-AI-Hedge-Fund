# Team Omega 3: what changed and why

*December 21, 2026. Research release. Nothing here is investment advice, and every number below is a hypothetical backtest.*

Omega 3 answers an outside review of Soula against [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) (Dec 20, 2026; Soula at `e04fdb2`, Virattt at `4b9a91e`). We checked each claim against our own code before acting on it, fixed what was wrong, regenerated every result and kept what we learned from Virattt's engineering. Their code is MIT-licensed; we adapted designs, not code, and credit them in `NOTICE`.

## 1. The review's claims, checked

| Claim | Verdict | Evidence |
| --- | --- | --- |
| Bitcoin cap undone by renormalising | **Confirmed.** `signals()` clipped Bitcoin to 30% of the sleeve and then renormalised, pushing it back over. 11 walk-forward records over 30% (max 35.6% on 2016-12-05). If Bitcoin were the only pick, the cap could be undone entirely. | `omega/core.py` v2.2 lines 76-79 |
| Selected governor missing from the stitched walk-forward run | **Confirmed.** Each yearly variant was scored with its own governor, but the final run never applied it (2021-2022 picked it). | `scripts/run_all.py` v2.2 line 47 |
| Bitcoin "open" was the previous exchange close | **Confirmed.** A Monday buy was credited with the weekend's Bitcoin move. | `omega/core.py` v2.2 lines 24-37 |
| Weekly routine printed the ticket before the reconcile stop | **Confirmed.** | `scripts/weekly.py` v2.2 lines 55-76 |
| 18 of 86 rebalances since 2023 ended with >50% in one asset | **Confirmed** (max 62.1% IEF, 2025-04-07). Allowed by the v2.2 rules. | `outputs/walkforward_transactions.csv` |
| Results lean on 2008; 2023-26 lagged SPY | **Confirmed** (see section 4). | `outputs/summary.json` → `sensitivity` |
| "Sunny wanted to stop adding risk at 15%" | **Not what was decided.** The recorded rule is an alert at 15% with no early selling. Omega 3 does not change the live rule on its own (see section 5). | owner decision, Dec 20, 2026 |

None of these changed the first live orders (Dec 21, 2026: XLU 40.5%, DBC 35.7%, XLE 23.7%). We re-ran the ticket under both the v2.2 and Omega 3 engines and got the same three orders.

## 2. Engine fixes (`omega/core.py`, `scripts/run_all.py`)

1. **Bitcoin cap** (`cap_weight`): cap after normalising; the excess goes pro rata to the other picks, or to T-bills if there are none. The cap now holds on every date (test 6).
2. **Bitcoin fill price**: the fill on exchange day *t* uses Yahoo's daily open for calendar day *t* (00:00 UTC, the prior evening in New York), so weekend moves land before Monday's fill (test 7).
3. **Walk-forward governor**: `simulate(gov=...)` accepts a per-date Series and the stitched run applies each year's selection (test 8).

## 3. New safeguards, adapted from Virattt

| Safeguard | Where | What it does |
| --- | --- | --- |
| Risk engine | `omega/risk.py` | "Conviction requests, risk disposes." Stages that only shrink: mandate whitelist, TQQQ cap, **per-position cap 50%**, **portfolio volatility cap 30%** (60-session covariance), gross cap 100%. Removed exposure goes to T-bills and is never redistributed. Every clamp is logged (`outputs/core_fixed_risk_clamps.csv`). Backtest and live ticket call the same function. |
| Kill switch | `omega/control.py`, `ledger/control.json` | Checked first by the live ticket and the weekly routine. Nothing in code clears it; only the owner resumes (`python3 -m omega.control resume`). |
| Reconcile before ticket | `scripts/weekly.py` | Ledger must match the broker to $0.01 **before** a ticket is produced. `--broker` is required once the ledger has entries. |
| Hash-chained journal | `ledger/journal.jsonl` | Each weekly record carries the hash of the one before it and of `fills.csv` / `cash_flows.csv`. An edited, deleted or reordered record, or a silently edited fill, breaks the chain and stops the next run (test 10). |
| Persistent peak and governor state | `ledger/state.json` | The live ticket remembers the running peak and whether the governor is on, so live follows the backtest's governor thresholds (halve at -15%, restore above -8%). |
| AI analyst desk and scorecards | `ai/analysts.py`, `ai/scorecard.py` | Analysts give a conviction in [-1, +1] with a horizon and a thesis; every prompt and response is hashed and kept; every analyst is graded on hit rate and slugging vs SPY and on rank IC. See `ai/README.md`. |

The two risk-limit numbers (50% and 30%) were fixed before the corrected backtest was run and were not tuned. They are safety rules, so they stay outside the 320-variant walk-forward grid.

## 4. Results (same data, costs and execution for every row)

Data: Yahoo, downloaded Dec 21, 2026, through the Dec 18 close. With this download the v2.2 code reproduces the published v2.2 figures exactly (14.91% CAGR, -40.80% worst drop).

| Walk-forward, 2004 to Dec 18, 2026 | CAGR | Sharpe | Worst drop | Calmar | Vol | Turnover/yr |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v2.2 as published (with the three defects) | 14.91% | 0.78 | -40.80% | 0.37 | 17.6% | 11.1x |
| **Corrected v2.2** (three fixes, same rules) | 14.58% | 0.77 | -41.26% | 0.35 | 17.3% | 10.8x |
| **Omega 3** (fixes + risk engine) | 13.22% | 0.74 | **-30.45%** | **0.43** | 16.3% | 8.9x |
| SPY | 10.53% | 0.54 | -55.19% | 0.19 | 18.7% | |

The fixes cost about 0.3 points a year. The Omega 3 risk engine costs about another 1.4 points a year and cuts the worst peak-to-trough drop by about 11 points. That drop ran from Jan 2018 to Mar 2020; the 40% floor never fired because it is measured from each year's opening value, so on the corrected v2.2 rules the account fell further than the 40% maximum-loss mandate implies. Omega 3 keeps that drop inside it.

Sensitivity checks the reviewer asked for (calendar-year CAGR):

| | 2004-2025 | 2004-2025 without 2008 | 2016-2025 | 2023-2025 | $10k from Jan 2023 to Dec 18, 2026 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Corrected v2.2 | 15.07% | 14.10% | 18.10% | 15.87% | $16,054 |
| Omega 3 | 13.64% | 13.05% | 18.53% | 12.82% | $14,830 |
| SPY | 10.62% | 13.61% | 14.72% | 22.87% | $20,006 |

Plainly: without 2008 the edge over SPY is small (about half a point for corrected v2.2, slightly negative for Omega 3), and since 2023 both trail SPY by a wide margin. Omega 3 is a better-protected strategy, not a higher-returning one. There is no evidence here that either beats SPY in any single year such as 2027.

Concentration since 2023: corrected v2.2 had 13 rebalances ending with one asset above 50% (max 62.1%); Omega 3 had none (max 50.0%). Bitcoin above its cap: 0 in both.

Omega 3 Core stress tests: double costs 13.4%, triple costs 12.8%, no Bitcoin 11.3%, real data only from 2011 16.4%, one-day-later execution 16.4%. Grid of all 320 variants under Omega 3 limits: median 11.6%, 10th-90th percentile 8.1% to 15.8%.

## 5. What the walk-forward rule picks for 2027, and what is live

With the engine corrected, the same pre-set selection rule now picks the **drawdown governor ON** for 2027 (150-day trend, blend momentum, top 3, no leverage, governor on). v2.2 picked it off. Under both the corrected v2.2 and Omega 3 limits the pick is the same. While the account is less than 15% below its peak, the governor changes nothing; below -15% it halves the risky book until the drawdown recovers above -8%.

**Owner decision, Dec 21, 2026: the live account trades Omega 3 in 2027.** December 2026 stays on the v2.2 settings. `live_config.json` names `live_config_omega3.json` as its successor from the Dec 31, 2026 decision close (the first 2027 trades, Jan 4), so the switch happens automatically and is logged on the ticket. Corrected v2.2 (arm C) runs on paper beside it. This choice was made before 2027 starts, so the experiment stays pre-registered.

## 6. Reproduce

```
python3 scripts/fetch.py data SPY QQQ IWM EFA EEM GLD TLT IEF SHY DBC BTC-USD TQQQ UPRO SH PSQ SQQQ XLK XLU XLE UUP SMH ^IRX ^TYX ^TNX ^FVX GC=F
python3 scripts/run_all.py --data data          # about 5 minutes; both books
python3 tests/test_core.py --data data          # 15 checks
python3 ai/scorecard.py --data data --history 2005-01-01
```
