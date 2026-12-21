<p align="center">
  <img src="assets/Solar3.png" alt="Soula" width="160">
</p>

<h1 align="center">Soula · AI Hedge Fund</h1>
<p align="center"><b>Omega 3</b> · Agentic AI Hedge fund cross-functional team · multi-asset · rotation systematic multi-asset rotation · independent risk guardian · AI research desk · validated walk-forward</p>
<p align="center"><i>By Sunny. Principles: integrity, transparency, love.</i></p>

<p align="center">
  <code>14.0% CAGR</code> · <code>-22.4% worst drawdown</code> · <code>Calmar 0.62</code> · <code>2004 to Dec 2026, walk-forward, hypothetical</code>
</p>

> **Research project, not investment advice.** Every performance figure below is a hypothetical backtest. Soula does not beat SPY with statistical confidence and does not beat QQQ on return. Its edge is risk control. See [Honest scorecard](#honest-scorecard).

---

## Contents

1. [Executive summary](#executive-summary)
2. [Fund architecture](#fund-architecture)
3. [The weekly investment process](#the-weekly-investment-process)
4. [Risk framework](#risk-framework)
5. [Performance](#performance)
6. [Honest scorecard](#honest-scorecard)
7. [Validation](#validation)
8. [Peer comparison](#peer-comparison)
9. [Live operations](#live-operations)
10. [Reproduce everything](#reproduce-everything)
11. [Repository map](#repository-map)
12. [Team, credits, licence](#team)

---

## Executive summary

| | |
| --- | --- |
| **Strategy** | Weekly, long-only momentum rotation across 12 liquid ETFs and Bitcoin, inverse-volatility weighted, with an optional trend-gated 3x Nasdaq-100 (TQQQ) sleeve |
| **Universe** | SPY, QQQ, IWM, EFA, EEM, GLD, TLT, IEF, SHY, DBC, XLU, XLE, BTC-USD (+ TQQQ sleeve) |
| **Cadence** | Decide at the last close of the week, trade at the next session's open |
| **Parameter governance** | Walk-forward: each year's settings chosen only from prior data, out of 320 variants |
| **Risk overlay** | Market-regime timing layer, 50% per-asset cap, 30% portfolio-volatility cap, 30% TQQQ cap, 40% maximum-loss floor |
| **Mandate** | Protect capital first; target equity-like returns with roughly half the drawdown of the index |
| **Live status** | **Omega 3 is live** in a dedicated Robinhood Agentic account ($10,000; opened Mon Dec 21, 2026 with the v2.2 three-fund ticket by owner choice, Omega 3 rebalances from the next weekly decision). The v2.2 rules continue on paper as the control (arm C) of the [2027 experiment](docs/experiment-2027.md). |

**What is new in Omega 3.** Soula studied the three leading open-source AI-fund projects and adopted the best of each, while keeping its own rules as the control:

| Learned from | Adopted in Omega 3 |
| --- | --- |
| [FinRL-X](https://github.com/AI4Finance-Foundation/FinRL-Trading) (AI4Finance, Apache-2.0) | Selection → allocation → timing → risk pipeline; market-regime timing overlay (`omega/regime.py`) |
| [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) (MIT) | Multi-analyst AI desk with scorecards; shrink-only risk manager; kill switch; hash-chained audit journal (`ai/`, `omega/risk.py`, `omega/control.py`) |
| [Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) (HKUDS, MIT) | Deflated Sharpe, stationary block bootstrap, frozen holdout (`omega/validate.py`) |

It also fixes three backtest defects found by an outside review (Bitcoin cap, Bitcoin fill prices, walk-forward governor). Full write-up: [`docs/omega3.md`](docs/omega3.md).

---

## Fund architecture

Omega 3 is organised like an institutional fund: three research teams feed one capital allocator, and an independent risk function can only shrink what the allocator proposes. Attribution results flow back to the validation team each week, and every arm is measured against the unchanged v2.2 rules as the control.

```mermaid
flowchart LR
    subgraph R["Research teams"]
        direction TB
        A["<b>AI Research Team</b><br/>analyst desk, scorecards<br/><i>after virattt</i>"]
        Q["<b>Quant Strategy Team</b><br/>momentum rotation, regime overlay<br/><i>after FinRL-X</i>"]
        V["<b>Research &amp; Validation</b><br/>deflated Sharpe, bootstrap, holdout<br/><i>after Vibe-Trading</i>"]
    end
    C["<b>Capital Allocation</b><br/>CIO: Sunny Sun<br/>target weights"]
    G["<b>Independent<br/>Risk Guardian</b><br/>shrink-only limits<br/>kill switch"]
    X["<b>Paper Trading<br/>&amp; Execution</b><br/>reconcile, then ticket<br/>next-open fills"]
    P["<b>Performance<br/>Attribution</b><br/>arms A to F<br/>audit journal"]
    K["<b>Control arm</b><br/>existing quant rules (v2.2)"]

    R --> C --> G --> X --> P
    P -. "measured against" .- K

    classDef team fill:#eaf2fd,stroke:#257de0,color:#191919;
    classDef cio fill:#fff1e8,stroke:#f47230,color:#191919;
    classDef risk fill:#fdecec,stroke:#ec4647,color:#191919;
    classDef ops fill:#e6f7f3,stroke:#00b894,color:#191919;
    class A,Q,V team;
    class C cio;
    class G risk;
    class X,P,K ops;
```

| Function | Owns | Code |
| --- | --- | --- |
| Quant Strategy | Signals, selection, weights, regime overlay | `omega/core.py`, `omega/regime.py` |
| AI Research | Analyst opinions, exclusions for arm D, scorecards | `ai/analysts.py`, `ai/scorecard.py`, `ai/ablation.py` |
| Research & Validation | Overfitting and luck tests, holdout | `omega/validate.py`, `scripts/run_all.py` |
| Capital Allocation | Final target weights, owner approvals | `omega/live.py`, `live_config*.json` |
| Risk Guardian | Position, volatility, leverage limits; halt | `omega/risk.py`, `omega/control.py` |
| Execution & Attribution | Reconciliation, tickets, paper arms, journal | `scripts/weekly.py`, `ledger/` (private) |

---

## The weekly investment process

One implementation (`omega/core.py`) drives the backtest and the live ticket, so what is tested is what trades.

```mermaid
flowchart LR
    D[("Market data<br/>27 series incl. VIX")] --> S1
    S1["<b>1 · Selection</b><br/>trend filter (SMA)<br/>momentum rank, top k"] --> S2
    S2["<b>2 · Allocation</b><br/>inverse-volatility weights<br/>vol target, TQQQ sleeve"] --> S3
    S3["<b>3 · Timing</b><br/>regime overlay<br/>exposure cap 100 / 90 / 70 / 50%"] --> S4
    S4["<b>4 · Risk engine</b><br/>50% per asset, 30% vol<br/>BTC and TQQQ caps"] --> S5
    S5["<b>5 · Account rules</b><br/>15% alert, 40% floor<br/>kill switch"] --> T["<b>Order ticket</b><br/>next-session open"]

    classDef step fill:#f7f7f7,stroke:#666666,color:#191919;
    class S1,S2,S3,S4,S5 step;
```

**Regime overlay (timing).** Shrink-only, adapted from FinRL-X defaults:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> RiskOn
    RiskOn: Risk-on, 100% exposure
    Caution: Caution, 90%
    RiskOff: Risk-off, 70%
    Shock: Fast risk-off, 50% up to 10 sessions
    RiskOn --> Caution: one stress signal, 2 weeks
    Caution --> RiskOff: trend broken and 13-week drop over 10% or VIX spike
    RiskOff --> Caution: signals ease
    Caution --> RiskOn: signals clear
    RiskOn --> Shock: SPY or QQQ falls 3% in 3 days
    Caution --> Shock: SPY or QQQ falls 3% in 3 days
    Shock --> RiskOn: SPY rebounds over 1% in 3 days
```

Signals: SPY below its 26-week trend, a 13-week drawdown over 10%, and a VIX robust z-score of 3 or more over three years. Excess weight goes to cash; nothing is ever levered up by the overlay.

---

## Risk framework

```mermaid
flowchart TB
    W["Proposed weights"] --> L1{"Per asset over 50%?"}
    L1 -- yes --> C1["Clamp to 50%, excess to cash"]
    L1 -- no --> L2
    C1 --> L2{"Portfolio vol over 30%?"}
    L2 -- yes --> C2["Scale down to 30%"]
    L2 -- no --> L3
    C2 --> L3{"TQQQ over 30%, BTC over 30% of sleeve?"}
    L3 -- yes --> C3["Clamp, redistribute or cash"]
    L3 -- no --> L4
    C3 --> L4{"Account 15% below peak?"}
    L4 -- yes --> A1["Alert owner, keep trading"]
    L4 -- no --> L5
    A1 --> L5{"Below 60% of year-open value?"}
    L5 -- yes --> F["Liquidate to T-bills<br/>for rest of year"]
    L5 -- no --> OK["Ticket"]

    classDef stop fill:#fdecec,stroke:#ec4647,color:#191919;
    classDef warn fill:#fff6e0,stroke:#f2a600,color:#191919;
    class F stop;
    class A1 warn;
```

| Limit | Omega 3 (live) | v2.2 (paper control, arm C) |
| --- | ---: | ---: |
| Max single asset | 50% | none |
| Portfolio volatility cap | 30% | none |
| Regime overlay | on | off |
| TQQQ sleeve | ≤ 30% | ≤ 30% |
| Bitcoin | ≤ 30% of rotation sleeve | ≤ 30% of rotation sleeve |
| Drawdown alert | 15% below peak (no forced selling) | same |
| Hard floor | 60% of year-open value (40% max loss) | same |
| Kill switch | `python3 -m omega.control halt "reason"`; only the owner resumes | same |

No early pre-stop: the owner chose Buffett-style discipline over panic selling (Dec 20, 2026). Because exits happen at the next session, a fast gap can end below the floor. Soula trades only its own dedicated account, never a joint account.

---

## Performance

All figures: walk-forward, Jan 2, 2004 to Dec 18, 2026, after per-asset spread and slippage costs, hypothetical.

![Growth of $10,000](assets/growth.png)

![Drawdown](assets/drawdown.png)

| Walk-forward 2004 to Dec 18, 2026 | CAGR | Sharpe | Worst drawdown | Calmar | $10k became |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Omega 3** | **14.00%** | 0.76 | **-22.4%** | **0.62** | $201k |
| Corrected v2.2 (control) | 14.58% | 0.77 | -41.3% | 0.35 | $226k |
| v2.2 as published (before fixes) | 14.91% | 0.78 | -40.8% | 0.37 | |
| QQQ (buy and hold) | 14.47% | 0.65 | -53.4% | 0.27 | $221k |
| SPY (buy and hold) | 10.53% | 0.54 | -55.2% | 0.19 | $99k |

| Out of sample and recent | Omega 3 | v2.2 | SPY | QQQ |
| --- | ---: | ---: | ---: | ---: |
| Frozen holdout 2019 to 2026 (CAGR / worst drop) | **17.9% / -20.0%** | 13.5% / -29.5% | 16.1% / -33.7% | 21.1% / -35.1% |
| 2023 to 2025 CAGR | 27.8% | 15.9% | 22.9% | 32.9% |
| $10k from Jan 2023 to Dec 18, 2026 | $20,356 | $16,054 | $20,006 | $26,005 |

**Stress tests (Omega Core settings):** trading costs x2 → 11.2% CAGR; x3 → 10.3%; no Bitcoin → 10.0%. Omega 3 is cost-sensitive and leans on a 30% TQQQ sleeve chosen by the walk-forward since 2018.

---

## Honest scorecard

**Why not just buy SPY or QQQ?** It is a fair question, and for many investors that is the right answer.

| Question | Answer from the data |
| --- | --- |
| Does Soula beat SPY? | On paper by about 3 to 4 points a year, but the bootstrap gives a 20 to 22% chance the true edge is zero or negative. Not statistically proven. |
| Does Soula beat QQQ? | No. QQQ has the higher return over the full period and the holdout. |
| What does Soula do better? | Drawdown. Omega 3's worst drop was -22% against -55% for SPY and -53% for QQQ, with the highest Calmar ratio in the table. |
| Omega 3 or v2.2? | Similar long-run return (14.0% vs 14.6%); Omega 3 halves the worst drop and led the 2019+ holdout. v2.2 kept more upside in strong trends. |
| Who should use it? | Someone who would sell in a 50% crash. A strategy you can hold beats a better one you abandon. |

A single index fund costs almost nothing, needs no weekly work, and has no model risk. Soula exists to test, in public and with real money at small scale, whether disciplined rules plus AI can deliver index-like returns with half the pain. The 2027 experiment measures exactly that, against SPY and QQQ arms.

---

## Validation

Following Vibe-Trading's research discipline (`omega/validate.py`):

| Test | Result | Reading |
| --- | --- | --- |
| Deflated Sharpe (960 trials) | ≈ 99.4% | Sharpe is unlikely to be pure selection luck (luck bar 0.33) |
| Block bootstrap vs SPY (21-day blocks, 2,000 runs) | Omega 3 +2.8%/yr (CI -2.8 to +8.3), P(≤0) 22% | Edge over SPY not significant |
| Block bootstrap vs QQQ | Omega 3 -1.3%/yr, P(≤0) 65% | No edge over QQQ |
| Frozen holdout (select 2004-18, test 2019+) | 17.9% / -20.0% | Held up out of sample, ahead of SPY, behind QQQ |
| AI analyst scorecard 2005+ | Momentum scout hit rate 51.8%, IC 0.09; regime sentinel IC 0.085, t 2.06 | Weak but real signal; AI contribution is measured, not assumed |

---

## Peer comparison

| Project | Published fund return | Comparable? |
| --- | --- | --- |
| FinRL-X Adaptive Rotation | 22.3% CAGR, Sharpe 1.10, -21.5% (2018 to Oct 2025) | Same window Omega 3: 15.4% / 0.69 / -22.4%. FinRL-X uses 28 hand-picked stocks, so survivorship bias is likely |
| FinRL-X Rolling | 25.9% CAGR, -39% | Same caveat |
| virattt/ai-hedge-fund | None published | Educational framework |
| Vibe-Trading | None published | Research agent framework |
| SPY / QQQ same window | 14.4% / 20.1% (ours) vs 14.1% / 19.6% (theirs) | Our data matches theirs |

---

## Live operations

```mermaid
sequenceDiagram
    autonumber
    participant M as Market close (Fri)
    participant W as weekly.py
    participant L as Ledger + journal
    participant B as Broker
    participant O as Owner
    M->>W: fetch data
    W->>L: kill switch? journal chain intact?
    W->>B: read positions
    W->>L: rebuild holdings from fills
    alt holdings differ by more than $0.01
        W-->>O: STOP before any ticket
    else reconciled
        W->>W: Omega pipeline → order ticket
        W->>L: value paper arms A to F, append hash-chained record
        W->>B: next-open orders (dedicated account only)
        W-->>O: alert only on failure, mismatch, 15% alert or floor
    end
```

```
python3 scripts/weekly.py --fetch --data data_live --broker broker_positions.csv [--ai ai/decisions.csv]
python3 -m omega.live --fetch --data data_live --holdings holdings.csv --config live_config.json       # live Omega 3 ticket only
python3 -m omega.live --fetch --data data_live --holdings holdings.csv --config live_config_v22.json   # v2.2 control ticket
python3 -m omega.control halt "reason" | resume | verify | status
```

**2027 experiment arms** (all from $10,000 on Dec 21, 2026): A SPY · B QQQ · C corrected v2.2 rules (control) · D rules + AI exclusions · E external AI fund · F Omega 3 (**live**). Details: [`docs/experiment-2027.md`](docs/experiment-2027.md). `ledger/` holds private account data and is never published.

---

## Reproduce everything

```
pip install -r requirements.txt
python3 scripts/fetch.py data SPY QQQ IWM EFA EEM GLD TLT IEF SHY DBC BTC-USD TQQQ UPRO SH PSQ SQQQ XLK XLU XLE UUP SMH ^IRX ^TYX ^TNX ^FVX GC=F ^VIX
python3 scripts/run_all.py --data data      # about 8 minutes; warns if data differs from the archived vintage
python3 tests/test_core.py --data data      # 17 checks
```

| Reviewer requirement | Where |
| --- | --- |
| Reproducibility | `scripts/run_all.py` regenerates every output; `outputs/outputs_manifest.json` has SHA-256 checksums |
| Data versions | `data_manifest/manifest.json`: hash, rows, range of all 27 inputs (vintage 2026-12-21-v1). Raw Yahoo files are not redistributed |
| One engine | `omega/core.py` is the only implementation of signals, risk and simulation, used by backtest and live |
| Realistic execution | Decide at the weekly close, fill at next open, per-asset costs, stress for delay, cost x2/x3, rebalance phase |
| Annual selections | `outputs/wf_parameter_selections.csv` (Omega 3), `corrected_v22_wf_parameter_selections.csv` |
| Daily books | `outputs/*_daily_valuations.csv`, `*_daily_weights.csv`, `*_transactions.csv`, `*_risk_events.csv`, `regime_overlay.csv` |
| AI contribution | `ai/` pre-registered ablation and scorecards (`outputs/rules_analyst_scorecard_2005.csv`) |
| Tests | `tests/test_core.py`: caps, no look-ahead, Bitcoin fills, governor, risk engine, kill switch, journal tamper, regime |

A fresh download may differ slightly because Yahoo revises adjusted prices.

---

## Repository map

```
omega/      core.py (engine) · risk.py · regime.py · validate.py · control.py · live.py
ai/         analysts.py · scorecard.py · ablation.py
scripts/    fetch.py · run_all.py · weekly.py
outputs/    every backtest book, summary.json, manifests
docs/       omega3.md · experiment-2027.md
tests/      test_core.py
assets/     logo, team chart, performance charts
live_config.json          live account (Omega 3)
live_config_omega3.json   Omega 3 arm F (same settings)
live_config_v22.json      v2.2 control, arm C
```

---

## Team

![Soula organization chart](assets/Soula%20organization%20chart%20with%20updated%20logo.png)

## Credits

Omega 3 adapts ideas from FinRL-X (AI4Finance Foundation, Apache-2.0), virattt/ai-hedge-fund (Virat Singh, MIT) and Vibe-Trading (HKUDS, MIT). See [`NOTICE`](NOTICE).

## License

Apache-2.0. All rights are reserved by the author.

## Disclaimer

This is a research and education project. It is not investment advice, an offer, or a solicitation. All performance figures are hypothetical backtests with known limitations, and past or simulated results do not guarantee future results. You can lose money, including more than the 40% loss limit in a fast market. Do your own research and consult a licensed professional before investing.
