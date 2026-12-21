# Omega 4 pre-registration (paper only)

*Written Dec 21, 2026, before any Omega 4 backtest was run. This file is committed on its own, ahead of the code and results, so its git timestamp proves the rules came first. Any later change is added at the bottom with a date and a reason, never edited in place.*

## Why Omega 4

Omega 3 protects capital well (worst walk-forward drop -22.4%) but lags in bull markets: from 2019 it earned about 17.9% a year against 21.1% for QQQ. Its momentum rotation weights picks by inverse volatility, which favours low-volatility funds (utilities, bonds, commodities) even when the stock market is in a clear uptrend. Omega 4 asks one question:

> **Does holding a fixed Nasdaq core, only while every Omega 3 trend and regime signal says "risk-on", capture more bull-market upside without giving up Omega 3's downside protection?**

## Honest limits of this test

- The idea came from looking at how Omega 3 did in 2019 to 2026. So the historical backtest is **not** a clean test. It can show whether the idea is broken, but it cannot prove the idea works.
- The only test that counts is **forward paper trading in 2027**, on data nobody has seen.
- The targets the owner proposed (CAGR at least 20%, Sharpe at least 1.2, Calmar at least 1.0, worst drop no more than 20%) are **research aspirations, not forecasts**. Very few funds sustain all four at once. If a backtest meets them all, that is more likely luck or overfitting than skill.

## The rules (fixed, one specification, no tuning)

Omega 4 = Omega 3 plus one new stage, the **bull core**, inserted after selection and allocation and before timing and the Risk Guardian.

1. Start from Omega 3's target weights for the decision close (same momentum selection, inverse-volatility allocation, TQQQ sleeve and Bitcoin cap, same parameters).
2. **Bull gate.** The gate is ON at a decision close only if all four hold:
   - QQQ closes above its 200-session average;
   - SPY closes above its 200-session average;
   - Omega 3's slow regime state is risk-on (book cap 100%);
   - Omega 3's fast risk-off is not active.
3. **When the gate is ON:** keep the TQQQ sleeve as Omega 3 sized it. Of the rest of the book, **50% goes to QQQ** (the core) and 50% to Omega 3's rotation picks, each scaled down by half. Cash the rotation left unallocated stays cash.
4. **When the gate is OFF:** Omega 4 holds exactly what Omega 3 holds. There is no other difference.
5. Omega 3's timing layer and Risk Guardian then run unchanged: 50% cap per asset (QQQ above 50% is cut to 50%, the excess goes to cash), 30% portfolio-volatility cap, TQQQ cap 30%, no borrowing.
6. Account rules unchanged from the live mandate: alert at 15% below peak (no forced selling), floor at 60% of the year's opening value (40% maximum loss), no pre-stop, no governor.

The only new numbers are the 50% core share and the 200-session averages. Both were set by judgement before testing (50/50 is the plainest split; 200 sessions is the standard trend filter already used by Omega 3). Neither will be tuned.

## What will be run, once

1. **History, same starting line as Omega 3.** $10,000 from Jan 2, 2004 to Dec 18, 2026, with the same data vintage (2026-12-21-v1 fetch), costs, execution (decide at the weekly close, trade at the next open) and the same 320-variant walk-forward selection Omega 3 uses, so the bull core is the only difference. Also the 2019-onward holdout (settings chosen on 2004 to 2018 only) and two stress tests (double costs, one extra day of delay). All results are reported, including bad ones.
2. **Forward paper account.** $10,000 on Monday Dec 21, 2026, the same day and capital as the live Omega 3 account. The first paper ticket uses the Dec 18, 2026 close and fills at the Dec 21 open. Settings: Omega 3's live parameters (`live_config_omega3.json`) plus the bull core. An Omega 3 paper shadow, SPY and QQQ run on the identical basis for a fair comparison. Paper fills use the next open from the same data source with the same cost model.

## How Omega 4 is judged (decided now)

Judged on **Jan 4 to Dec 31, 2027 paper results only**, after costs.

Omega 4 may be proposed for real money only if **all** of these hold on Dec 31, 2027:

1. Its return beats Omega 3 (the live account and the Omega 3 paper shadow).
2. Its return beats QQQ.
3. Its worst drop from peak stays within 20%.
4. It never hit the floor.

Even then it is a proposal to the owner, not an automatic switch, and the report will say that one year of one account is weak evidence. If the paper account falls 25% below its peak at any time, the experiment is reported to the owner straight away.

Reports at 30, 90, 180 and 365 days, including bad news. The live account (Omega 3, `live_config.json`) is not affected by anything in this file.
