# Soula: Robinhood Agentic account setup and agent rules

Checked against Robinhood's support pages on Dec 20, 2026: [Agentic Trading overview](https://robinhood.com/us/en/support/articles/agentic-trading-overview/), [Setting up an agent](https://robinhood.com/us/en/support/articles/setting-up-an-agent/), [Onboarding an external agent](https://robinhood.com/us/en/support/articles/onboarding-an-external-agent/). Robinhood changes these screens, so follow what the app shows you.

## A. What Sunny does (Sunday). Claude never sees a password, a 2FA code or an account number.

1. **Open the Agentic account.** In the Robinhood app, open the **Agents** tab and follow the prompts. Name it **Soula**.
   - Choose a **cash** account and **untick the margin agreement**. Soula uses no leverage.
   - Sign the account agreement and the agentic agreement.
2. **Fund it from your individual account only.** On the Agentic account's home screen, tap **Transfer assets** (or Add money), choose the **individual** account and transfer the amount Soula may trade. Never pick the joint account as the source.
3. **Connect Claude.** In claude.ai, go to **Settings → Connectors → Add custom connector** and paste `https://agent.robinhood.com/mcp/trading`. Check the address on Robinhood's own page first. Sign in on Robinhood's page and approve.
4. **Set trade approvals.** For the first trades on Monday, leave approvals **on**: the agent proposes each order and you tap to confirm. Once Monday's three orders look right, turn approvals **off** in **Agent settings** (gear icon), so the agent runs on its own as you decided.
5. **Tell Claude it's connected** in this project. The connector reaches a new session when you next send a message.

## B. Rules the agent follows (written into Soula's runbook)

| Rule | Detail |
| --- | --- |
| Trade only the Soula Agentic account | Robinhood lets the agent **read** all your accounts. Soula's agent never queries, reads or trades the joint account, and never reads the individual account after funding |
| Orders only from the rules | Every order must come from `omega.live`'s ticket (the same code as the backtest). The agent places no discretionary trades. AI ideas go only to the logged 2027 experiment arm |
| Timing | Decide on Friday's close (Thursday's in holiday weeks), then trade the next session after 9:45 AM ET. Limit or dollar orders in regular hours. Sells go first |
| Band | No trade unless the weights moved by 10% or more |
| Risk | 15% drawdown: alert Sunny, keep following the rules. $6,000 floor: sell everything to T-bills (SGOV or BIL) at the next session, then stop until Sunny decides. No pre-stop |
| Mandate | Approved tickers only, TQQQ at most 30%, no margin, no options |
| Logging | Every ticket, order, fill, fee and skipped trade goes to the ledger and `decisions.csv`. The ledger reconciles to $0.01 |
| Stop switch | If anything doesn't match (the account value, an unknown position, an order error), the agent stops, places nothing and tells Sunny |

## C. Fallback for Monday
If the Agentic account isn't funded or connected by **9:30 AM ET Monday**, place the three ticket orders by hand **in the Agentic account** once the money has arrived there. If the transfer hasn't settled yet, wait a day rather than using any other account.

## D. To pause or disconnect
In the app, open the Agentic account's **Agent settings** and pause or disconnect the agent. You can also remove the connector in claude.ai under Settings → Connectors.
