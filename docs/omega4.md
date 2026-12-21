# Omega 4 research: results of the pre-registered test

*December 21, 2026. Paper research only. Every number below is a hypothetical backtest after modelled costs. Nothing here is investment advice. The live account trades Omega 3 and is not affected.*

The rules were written down and pushed first, in [omega4-preregistration.md](omega4-preregistration.md), and then tested exactly once. No setting was changed after seeing a result.

**The idea:** hold a fixed Nasdaq core (half of the non-TQQQ book in QQQ) only while QQQ and SPY are above their 200-day averages and Omega 3's regime says risk-on. Otherwise hold exactly Omega 3. Code: `omega/bull.py`; history test: `scripts/omega4_research.py`; forward paper account: `scripts/paper_omega4.py`.

## Result: the bull core did not help

$10,000, same starting line as Omega 3: Jan 2, 2004 to Dec 18, 2026, same data, costs, execution and 320-variant walk-forward selection.

| | CAGR | Sharpe | Worst drop | Calmar | $10k became |
| --- | ---: | ---: | ---: | ---: | ---: |
| Omega 3 | **13.97%** | **0.76** | **-22.4%** | **0.62** | **$200,393** |
| Omega 4 | 11.17% | 0.60 | -22.8% | 0.49 | $113,225 |
| QQQ | 14.47% | 0.65 | -53.4% | 0.27 | $220,796 |
| SPY | 10.53% | 0.54 | -55.2% | 0.19 | $99,294 |

| Window | Omega 3 | Omega 4 | QQQ | SPY |
| --- | ---: | ---: | ---: | ---: |
| Walk-forward 2019 on, CAGR / worst drop | 16.3% / -20.0% | 15.9% / -22.6% | 21.1% / -35.1% | 16.1% / -33.7% |
| Holdout 2019 on (settings chosen on 2004-2018 only) | 17.9% / -20.0% | 17.0% / -24.4% | 21.1% / -35.1% | 16.1% / -33.7% |
| Walk-forward 2023 on | 20.2% / -18.7% | 20.4% / -19.6% | 27.6% / -22.8% | 19.3% / -18.8% |
| Stress: double costs (holdout settings, 2004 on) | 15.5% | 14.1% | | |
| Stress: one extra day of delay | 16.2% | 15.8% | | |

Against the owner's proposed targets (CAGR at least 20%, Sharpe at least 1.2, Calmar at least 1.0, worst drop within 20%, beat QQQ after costs), Omega 4 meets **none** over the full history and none in the 2019 holdout.

Block bootstrap of daily returns: Omega 4 trailed Omega 3 by 2.4 points a year (90% range -4.9 to -0.0); the probability that it did no better than Omega 3 is 95%.

## Why it failed

- **Whipsaw.** The gate was on 64% of days since 2004. A 200-day filter is slow to turn off and slow to turn on, so the QQQ core was often bought late in a rally and sold after the fall. 2020 is the clearest case: Omega 4 made 22.5% against Omega 3's 38.9%.
- **It displaced better picks.** Omega 3's momentum rotation already holds QQQ or SPY when they lead. When something else leads, the fixed core cut that winner in half: 2005 (-9.0% against +14.9%), 2016 (16.7% against 24.7%) and 2017 (64.3% against 72.6%).
- **It changed what the walk-forward picks.** With the core in place, the selection preferred a bigger TQQQ sleeve in some years (2004-05, 2011), which added risk where it did not pay.
- It did help in some years (2019 +4.4 points, 2021 +12.4, 2023 +5.4), but not enough to make up for the rest.

## What happens now

Following the pre-registration, Omega 4 is **not tuned or rescued**. Changing the rules after seeing this result would be exactly the overfitting the pre-registration exists to prevent.

The forward paper account still runs as registered, because the forward test is what counts and it costs nothing: $10,000 from Mon Dec 21, 2026, next to an Omega 3 shadow, SPY and QQQ on the identical basis (`python3 scripts/paper_omega4.py --data data_live --fetch`). On Dec 18 the bull gate is **off** (QQQ is below its 200-day average and the regime is neutral), so Omega 4's opening paper ticket is identical to Omega 3's: DBC $5,000, XLE $3,593, cash $1,407. The two only diverge once the gate turns on.

Judgement on Dec 31, 2027, by the pre-registered rules: Omega 4 must beat Omega 3 and QQQ after costs, stay within a 20% worst drop, and never hit the floor. Given this history, that is unlikely, and the 2027 report will say so either way.

Any new upside idea is a new version (Omega 4.1 or 5), with its own pre-registration before any test, and judged only on data after its registration date.
