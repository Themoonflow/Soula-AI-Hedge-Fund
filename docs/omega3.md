# Team Omega 3: what we learned from the top three AI-fund projects

*December 21, 2026. Research release. Every number below is a hypothetical backtest. Nothing here is investment advice.*

Omega 3 keeps Soula's quantitative strategy and adds the best idea from each of three open-source projects. It follows the owner's design: three research teams feed capital allocation, an independent Risk Guardian sits after allocation, then paper trading, then performance attribution feeding back into validation. The existing rules stay as the control portfolio.

| Project | Its strength | What Omega 3 took | Where |
| --- | --- | --- | --- |
| [FinRL-X](https://github.com/AI4Finance-Foundation/FinRL-Trading) (AI4Finance, Apache-2.0) | Quant strategy and portfolio construction | The weight pipeline *selection → allocation → timing → risk*, and its market-regime timing layer with its default thresholds | `omega/regime.py` |
| [AI Hedge Fund](https://github.com/virattt/ai-hedge-fund) (virattt, MIT) | Multi-agent decisions | A risk engine that can only shrink positions, a kill switch, a hash-chained ledger, and analyst scorecards | `omega/risk.py`, `omega/control.py`, `ai/` |
| [Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) (HKUDS, MIT) | Research, backtesting and validation | Deflated Sharpe for the number of variants searched, block-bootstrap confidence intervals, and a train → select → freeze → test holdout | `omega/validate.py` |

**Omega 3 is live.** On Dec 21, 2026 the owner switched the live account to Omega 3. The first orders that day were the v2.2 three-fund ticket; Omega 3 rebalances from those holdings at the next weekly decision (`live_config.json`, same settings as `live_config_omega3.json`). The v2.2 settings continue on paper as the control, arm C (`live_config_v22.json`).

## 1. The outside review's findings, checked against the code

| Claim | Verdict |
| --- | --- |
| Bitcoin cap undone by renormalising | **Confirmed and fixed.** There were 11 walk-forward records over 30%, the largest 35.6% on 2016-12-05. The cap now holds on every date. |
| Selected governor missing from the stitched walk-forward run | **Confirmed and fixed.** 2021 and 2022 picked the governor, but the final run never applied it. |
| Bitcoin "open" was the previous exchange close | **Confirmed and fixed.** Monday buys were credited with the weekend's move. Fills now use the calendar-day open. |
| Weekly routine printed the ticket before the reconcile stop | **Confirmed and fixed.** Reconciliation now runs first. |
| 18 of 86 rebalances since 2023 ended above 50% in one asset | **Confirmed.** Omega 3 caps every asset at 50%. |
| "Sunny wanted to stop adding risk at 15%" | **Not the recorded decision.** The rule is an alert at 15% with no early selling. Live rules are the owner's call. |

None of these fixes changed the v2.2 orders for Dec 21, 2026 (XLU, DBC, XLE); the first Omega 3 rebalance (Dec 24 decision) will sell XLU and add to DBC and XLE, keeping some cash.

## 2. The Omega 3 pipeline

1. **Selection:** momentum ranking of 12 ETFs plus Bitcoin, unchanged.
2. **Allocation:** inverse volatility, with the corrected Bitcoin cap.
3. **Timing (new, from FinRL-X):** the slow regime is scored weekly. It counts three things: SPY below its 26-week average, a 13-week drawdown of 10% or more, and VIX at 3 robust standard deviations. Risk-on allows the risky book up to 100%, neutral up to 90% and risk-off up to 70%. A new state must hold for 2 weeks before it is adopted. Fast risk-off is checked daily: a 3-day fall of 3% or more in SPY or QQQ caps the book at 50% for up to 10 sessions. This is the only rule that trades between weekly decisions. We used FinRL-X's default thresholds and did not tune them on Soula data. We left out its volatility-shock trigger, stock-group caps and stop-losses.
4. **Risk Guardian (from Virattt):** a mandate whitelist, the TQQQ cap, a 50% cap per asset, a 30% cap on portfolio volatility and a gross cap. Each step only shrinks positions, and every clamp is logged.
5. **Account rules:** a 15% alert, the floor at 60% of the year's opening value, and the optional drawdown governor.
6. **Paper trading and attribution:** the weekly routine values every arm, and the analyst scorecard grades every AI analyst against SPY.

The walk-forward rule then chooses the strategy settings each January from 320 variants, using prior data only, under these rules.

## 3. Results: walk-forward 2004 to Dec 18, 2026

Same data (Yahoo vintage 2026-12-21-v1), costs and execution for every row.

| | CAGR | Sharpe | Worst drop | Calmar | 2023 to 2025 a year | $10k, Jan 2023 to Dec 18, 2026 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v2.2 as published (three bugs) | 14.91% | 0.78 | -40.8% | 0.37 | | |
| **Corrected v2.2 (control)** | 14.58% | 0.77 | -41.3% | 0.35 | 15.9% | $16,054 |
| Omega 3 draft (risk engine only) | 13.22% | 0.74 | -30.4% | 0.43 | 12.8% | $14,830 |
| **Omega 3** (risk engine + regime) | 14.00% | 0.76 | **-22.4%** | **0.62** | **27.8%** | **$20,356** |
| SPY | 10.53% | 0.54 | -55.2% | 0.19 | 22.9% | $20,006 |
| QQQ | 14.47% | 0.65 | -53.4% | 0.27 | 32.9% | $26,005 |

What this says:
- **Omega 3 nearly halves the worst drop** compared with the v2.2 rules (-22% against -41%), for about 0.6 points a year less return. Its Calmar ratio (return per unit of worst drop) is the best of any row.
- Since 2018 the timing layer has made the walk-forward rule choose a 30% leveraged Nasdaq sleeve (TQQQ), and that sleeve drove 2023 to 2025. **Omega 3 is more sensitive to costs:** at double costs it falls to 11.2% (Core settings), and without Bitcoin to 10.0%.
- Omega 3 trades more often: 11.5 times a year against 10.8, and 127 rebalances since 2023 against 86.

## 4. Validation (Vibe-Trading methods)

| Test | Corrected v2.2 | Omega 3 |
| --- | ---: | ---: |
| Deflated Sharpe probability, counting all 960 variants searched (must be above 95%) | 99.5%, survives | 99.4%, survives |
| Mean excess return over SPY a year (block bootstrap, 5% to 95% range) | +3.4% (-2.9% to +9.6%) | +2.8% (-2.8% to +8.3%) |
| Probability the true excess over SPY is zero or less | 20% | 22% |
| Mean excess over QQQ a year | -0.7% | -1.3% |
| **Holdout:** settings chosen on 2004 to 2018 only, frozen, tested 2019 to 2026 | 13.5% a year, -29.5% worst drop | **17.9% a year, -20.0% worst drop** |
| SPY / QQQ over the same holdout | 16.1% / 21.1%, -33.7% / -35.1% | |

In plain words, the Sharpe ratios pass the test for luck from searching many variants. Neither strategy beats SPY with statistical confidence, and neither beats QQQ at all. In the untouched holdout, Omega 3 beat SPY with a much smaller worst drop and trailed QQQ. The variants are highly correlated, so the luck bar is lenient. Treat a pass as necessary, not sufficient.

## 5. Omega 3 against the three projects

Only FinRL-X publishes a long performance record, so it is the only one that can be compared number for number. We measured Soula over FinRL-X's exact window (Jan 2, 2018 to Oct 31, 2025).

| Jan 2018 to Oct 2025 | CAGR | Sharpe | Worst drop | Calmar |
| --- | ---: | ---: | ---: | ---: |
| FinRL-X Rolling Strategy (published) | 25.9% | 0.93 | -39.0% | 0.66 |
| FinRL-X Adaptive Rotation (published) | 22.3% | 1.10 | -21.5% | 1.04 |
| **Soula Omega 3** | 15.4% | 0.69 | -22.4% | 0.69 |
| Soula corrected v2.2 (control) | 11.6% | 0.56 | -41.3% | 0.28 |
| SPY: FinRL-X's data / ours | 14.1% / 14.4% | 0.72 / 0.66 | -33.7% / -33.7% | 0.42 / 0.43 |
| QQQ: FinRL-X's data / ours | 19.6% / 20.1% | 0.81 / 0.77 | -35.1% / -35.1% | 0.56 / 0.57 |

Our SPY and QQQ figures match FinRL-X's within half a point, so the windows are comparable. On its published numbers FinRL-X is clearly ahead. Two cautions apply before reading that as skill:
- FinRL-X's rotation trades 28 hand-picked names, mostly large US stocks such as NVDA, META and TSLA. Its configuration lists those names today. A list chosen in 2025 that is backtested from 2018 carries survivorship bias, and the README does not say the list was fixed in advance.
- Its results are a single backtest. We found no published multiple-testing correction, walk-forward selection or holdout. We could not rerun it, because it needs a paid fundamentals feed (FMP).

**Virattt** publishes no performance record. It is a configurable engine whose analysts need paid data and LLM calls, so there is nothing to compare. Its example mandate can join the 2027 test as arm E if someone runs it.

**Vibe-Trading** is a research platform, not a fund. It has no strategy of its own to compare; its contribution to Soula is the validation methods.

## 6. What happens next

- The live account trades Omega 3 from Dec 21, 2026 (owner's decision); corrected v2.2 is the paper control (arm C).
- Omega 3 runs on paper as arm F from Dec 21, 2026, valued every week beside SPY, QQQ, corrected v2.2 and Core (`scripts/weekly.py`). Its fast risk-off rule needs a daily check, which the weekly routine does not do. The paper arm's simulator applies it daily.
- After 2027 the same validation suite runs on the forward record. That forward record is the evidence that counts.

## Reproduce

```
python3 scripts/fetch.py data SPY QQQ IWM EFA EEM GLD TLT IEF SHY DBC BTC-USD TQQQ UPRO SH PSQ SQQQ XLK XLU XLE UUP SMH ^IRX ^TYX ^TNX ^FVX GC=F ^VIX
python3 scripts/run_all.py --data data          # about 8 minutes: three books, validation, FinRL-X window
python3 tests/test_core.py --data data          # 17 checks
```
