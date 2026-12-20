# Measuring the AI contribution

**Today the AI contributes nothing measurable to Omega's results.** Every historical trade comes from fixed rules. Large language models cannot be fairly backtested on past markets, because they were trained on text describing what happened afterwards.

The contribution is measured forward, in the 2027 paper evaluation, as a controlled ablation:

| Arm | What it does |
| --- | --- |
| Rules only | Omega's rules, unchanged. The control. |
| Rules + AI | Same rules. An AI reviewer may exclude one picked asset for one week, with a written reason and dated public evidence. The excluded weight goes to T-bills. The AI can never add an asset or increase risk. |

Protocol:
1. Each decision is logged in `decisions.csv` (template provided) before the next session opens. Late entries are rejected automatically.
2. Both arms use identical prices, costs, execution and risk rules (`omega/core.py`).
3. `ablation.py` reports both ending values, the gross AI effect, the AI bills and the net effect in dollars.
4. The AI is credited only if the net effect is positive after its bills. Results are reported at 30, 90, 180 and 365 days, including the losing ones.
