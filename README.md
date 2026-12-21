![Soula](assets/Solar3.png)

# Soula · AI Hedge Fund

Soula: an open-source, AI-native, multi-strategy hedge fund research project. Walk-forward strategies, strict risk limits, and a pre-registered test of whether AI adds value. Not investment advice.

*Team Omega 3 research package. By Sunny. Principles: integrity, transparency, love.*

Soula is an open-source AI hedge fund research project. Team Omega's strategy is a weekly, rules-based, long-only rotation across 12 liquid ETFs and Bitcoin, with an optional trend-gated 3x Nasdaq-100 sleeve. **All results are hypothetical backtests. Nothing here is investment advice.**

## Team

Team Omega's eight roles and what each one does:

![Soula organization chart](assets/Soula%20organization%20chart%20with%20updated%20logo.png)

## What Omega 3 adds (Dec 21, 2026)

An outside review compared Soula with [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund). We verified its findings against our code, fixed three backtest defects, regenerated every result, and adopted Virattt's best safety engineering. Full write-up: [`docs/omega3.md`](docs/omega3.md).

| Walk-forward 2004 to Dec 18, 2026 (hypothetical) | CAGR | Sharpe | Worst drop |
| --- | ---: | ---: | ---: |
| v2.2 as published | 14.91% | 0.78 | -40.8% |
| Corrected v2.2 (three engine fixes) | 14.58% | 0.77 | -41.3% |
| **Omega 3** (fixes + risk engine) | 13.22% | 0.74 | **-30.5%** |
| SPY | 10.53% | 0.54 | -55.2% |

- **Fixed:** the Bitcoin cap now holds; Bitcoin fills no longer receive the weekend's move; the walk-forward run applies each year's selected drawdown governor.
- **Risk engine** (`omega/risk.py`): limits that only shrink exposure, 50% per-asset cap, 30% portfolio-volatility cap, every clamp logged; same code in backtest and live.
- **Operations:** a kill switch, reconcile-before-ticket, and a hash-chained journal of every weekly run (`omega/control.py`).
- **AI desk:** analysts give scored views with hashed prompts and responses; a public scorecard grades every analyst against SPY (`ai/`).
- **2027 experiment:** six arms, with AI-vs-rules (D vs C) as the primary test ([`docs/experiment-2027.md`](docs/experiment-2027.md)).

Since 2023 every version trails SPY, and without 2008 the long-run edge is small. Omega 3 is better protected, not higher returning. The owner approved Omega 3 for the live account from the first 2027 decision (Dec 31, 2026 close); December 2026 stays on v2.2 (`live_config.json` → `next`).

## What v2.1 adds for reviewers

| Requirement | Where |
| --- | --- |
| Independent reproducibility | `scripts/run_all.py` regenerates every output; `outputs/outputs_manifest.json` lists SHA-256 checksums of each output |
| Historical data versions | `data_manifest/manifest.json`: SHA-256, rows and date range of all 26 input files (vintage 2026-12-21-v1, used for Omega 3). Raw files are not redistributed (Yahoo terms); `scripts/fetch.py` re-downloads them |
| Consistent risk constraints | `omega/core.py` is the only implementation of signals, risk rules and simulation; the backtest and the live ticket (`omega/live.py`) both call it |
| Realistic execution | Decide at the last close of each week; trade at the next session's open; per-asset spread/slippage costs; stress tests for delay, cost x2/x3 and rebalance phase |
| Annual parameter selections | `outputs/wf_parameter_selections.csv` (each year chosen from prior data only, 320 variants) |
| Daily portfolio valuations | `outputs/*_daily_valuations.csv`, `outputs/*_daily_weights.csv` |
| Transaction-level records | `outputs/*_transactions.csv` (date, ticker, side, weights, notional, cost, reason) and `outputs/*_risk_events.csv` |
| Measurable AI contribution | `ai/`: none today, stated plainly; a pre-registered ablation (rules-only vs rules+AI exclusions) for forward paper testing |
| Tests | `tests/test_core.py`: weight validity, caps, no look-ahead, ledger reconciliation, execution lag, risk-stop trigger |

## Reproduce

```
pip install -r requirements.txt
python3 scripts/fetch.py data SPY QQQ IWM EFA EEM GLD TLT IEF SHY DBC BTC-USD TQQQ UPRO SH PSQ SQQQ XLK XLU XLE UUP SMH ^IRX ^TYX ^TNX ^FVX GC=F
python3 scripts/run_all.py --data data      # warns if your data differs from the archived vintage
python3 tests/test_core.py --data data      # 15 checks
```

With the archived vintage, outputs match `outputs/outputs_manifest.json`. A fresh download may differ slightly because Yahoo revises adjusted prices.

## Weekly ticket (no orders are placed)

```
python3 -m omega.live --fetch --data data_live --holdings holdings.csv --config live_config.json
```

`live_config.json` holds the walk-forward selection for 2027; `live_config_core.json` holds the fixed Omega Core settings.

## Weekly routine (live from Dec 21, 2026)

After the decision close (Friday, or Thursday in holiday weeks), run:

```
python3 scripts/weekly.py --fetch --data data_live --broker broker_positions.csv [--ai ai/decisions.csv]
```

It checks the kill switch and the journal chain, rebuilds holdings from `ledger/fills.csv` and `ledger/cash_flows.csv`, reconciles them to the broker to $0.01 and stops **before** any ticket if they differ, prints the order ticket from `omega.live`, values the 2027 paper arms (SPY, QQQ, corrected rules, Omega 3, Core, all from $10,000 on Dec 21, 2026) and appends a hash-chained record to `ledger/journal.jsonl`. Halt everything with `python3 -m omega.control halt "reason"`; only the owner resumes. AI exclusions for the experimental arm go in `ai/decisions.csv` before the next session opens. `ledger/` holds private account data and is kept out of the public repository.

## Risk rules (identical in backtest and live)

Alert at 15% below the running peak (logged, trading continues; no panic selling). No early pre-stop (removed Dec 20, 2026). Floor at 60% of the mandate year's opening value (the 40% maximum loss), checked at each close: liquidate at the next session to T-bills for the rest of the year. Because the exit happens at the next session, a fast gap can end below the floor. Soula trades only its own Robinhood account, never a joint account. TQQQ at most 30%; Bitcoin at most 30% of the rotation sleeve (enforced after normalisation since Omega 3); approved tickers only. Omega 3 configs add a 50% per-asset cap and a 30% portfolio-volatility cap.

## License

Apache-2.0. All rights are reserved by the author.

## Disclaimer

This is a research and education project. It is not investment advice, an offer, or a solicitation. All performance figures are hypothetical backtests with known limitations, and past or simulated results do not guarantee future results. You can lose money, including more than the 40% loss limit in a fast market. Do your own research and consult a licensed professional before investing.
