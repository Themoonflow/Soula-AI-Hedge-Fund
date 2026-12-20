![Soula](assets/Solar3.png)

# Soula · AI Hedge Fund

Soula: an open-source, AI-native, multi-strategy hedge fund research project. Walk-forward strategies, strict risk limits, and a pre-registered test of whether AI adds value. Not investment advice.

*Team Omega v2.2 research package. By Sunny. Principles: integrity, transparency, love.*

Soula is an open-source AI hedge fund research project. Team Omega's strategy is a weekly, rules-based, long-only rotation across 12 liquid ETFs and Bitcoin, with an optional trend-gated 3x Nasdaq-100 sleeve. **All results are hypothetical backtests. Nothing here is investment advice.**

## Team

Team Omega's eight roles and what each one does:

![Soula organization chart](assets/Soula%20organization%20chart%20with%20updated%20logo.png)

## What v2.1 adds for reviewers

| Requirement | Where |
| --- | --- |
| Independent reproducibility | `scripts/run_all.py` regenerates every output; `outputs/outputs_manifest.json` lists SHA-256 checksums of each output |
| Historical data versions | `data_manifest/manifest.json`: SHA-256, rows and date range of all 31 input files (vintage 2026-12-20-v1). Raw files are not redistributed (Yahoo terms); `scripts/fetch.py` re-downloads them |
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
python3 tests/test_core.py --data data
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

It rebuilds holdings from `ledger/fills.csv` and `ledger/cash_flows.csv`, reconciles them to the broker to $0.01 (it stops if they differ), prints the order ticket from `omega.live`, values the paper arms (rules-only walk-forward and Core, both from $10,000 on Dec 21, 2026) and appends everything to `ledger/weekly_log.csv`. AI exclusions for the experimental arm go in `ai/decisions.csv` before the next session opens. `ledger/` holds private account data and is kept out of the public repository.

## Risk rules (identical in backtest and live)

Alert at 15% below the running peak (logged, trading continues; no panic selling). No early pre-stop (removed Dec 20, 2026). Floor at 60% of the mandate year's opening value (the 40% maximum loss), checked at each close: liquidate at the next session to T-bills for the rest of the year. Because the exit happens at the next session, a fast gap can end below the floor. Soula trades only its own Robinhood account, never a joint account. TQQQ at most 30%; Bitcoin at most 30% of the rotation sleeve; approved tickers only.

## License

Not chosen yet. Until a licence file is added, all rights are reserved by the author.

## Disclaimer

This is a research and education project. It is not investment advice, an offer, or a solicitation. All performance figures are hypothetical backtests with known limitations, and past or simulated results do not guarantee future results. You can lose money, including more than the 40% loss limit in a fast market. Do your own research and consult a licensed professional before investing.
