# The 2027 head-to-head (pre-registration draft)

*Draft, Dec 21, 2026. It becomes binding when the owner freezes it before the first 2027 session. After that, changes are logged here with a date and a reason, never made silently.*

Six portfolios, each starting from the same capital on the same first session, valued on the same closes, with the same cost assumptions. All but the live account are paper.

| Arm | Strategy | Question | How it is valued |
| --- | --- | --- | --- |
| A | SPY | Can active management beat the market? | `scripts/weekly.py` paper arm `A_SPY` |
| B | QQQ | Can it beat tech-heavy investing? | paper arm `B_QQQ` |
| C | Omega rules, corrected engine, v2.2 limits | Do the rules earn excess return? | paper arm `C_rules_corrected` |
| D | Arm C + AI exclusions | **Does AI add value to the same rules?** | `ai/ablation.py` (rules vs rules + logged AI exclusions) |
| E | An external AI fund (e.g. Virattt's example mandate or FinRL-X's paper ensemble) | Can AI stock selection earn excess return? | Recorded by hand in `ledger/external_arms.csv` from that project's own paper run. Optional: it needs a paid fundamentals data feed. |
| F | Omega 3 (corrected engine + risk engine + regime overlay) | Do the extra safeguards improve risk-adjusted return? | paper arm `F_omega3` |
| G | Omega 4 (Omega 3 + bull-market Nasdaq core), paper only | Does a trend-gated QQQ core add bull-market upside? | `scripts/paper_omega4.py`, from $10,000 on Dec 21, 2026; rules in `docs/omega4-preregistration.md` |

**The primary test is D versus C.** It measures, in dollars after the AI bill, what AI adds to an otherwise identical strategy.

Rules fixed in advance:

1. Strategy definitions are frozen for the year: the configs, `omega/core.py`, `omega/risk.py` and the analyst prompts in `ai/analysts.py`, at the git commit named when the plan is frozen.
2. AI powers in arm D are only the pre-registered ones: exclude a rules-picked asset for one week, with a written reason, logged before the next session opens. Late entries are rejected automatically. The AI can never add an asset or increase exposure.
3. Every AI view and its cost is logged (`ai/views.csv`) and scored (`ai/scorecard.py`), including analysts that lose.
4. Reports at 30, 90, 180 and 365 days, after trading costs, data costs and AI inference costs, including the losing ones.
5. Success for D is a positive net dollar effect versus C after AI costs at 365 days. With one year and one account this is weak evidence either way, and the report will say so.
6. The live account trades F (Omega 3), the owner's decision of Dec 21, 2026. The first live orders (Mon Dec 21) were the v2.2 three-fund ticket (XLU, DBC, XLE), by the owner's choice; Omega 3 rebalances from those holdings at the next weekly decision (Dec 24 close). C (v2.2 settings on the corrected engine, `live_config_v22.json`) runs on paper as the control.
