# After hours, the long side: the forward test (paper)

Written 2026-12-14, before any session after the research has been read for this rule. One
of the three leads the owner chose to forward-test. The short side already has its own paper
ledger (since 2026-11-09). This adds the long cell to the same ledger, because the same
evening's reading finds both.

## The rule, unchanged from the research

From [REPORT.md](REPORT.md): **a company of $300M to $2B up 5% to 15% half an hour after an
after-close results 8-K, bought at the high of the next minute that trades, sold at the next
open.** Research: +1.05% (2010–2017), +0.76% (2005–2009), +0.11% (2018–2022, negative in
2020, 2021 and 2022).

- The reading is the short side's reading, unchanged (`after_hours_paper.reading`): 8-K item
  2.02 accepted 16:00 to 18:30, read 30 minutes later (no earlier than 16:30, no later than
  19:30) against the last regular-session price. $50,000 or more traded after hours, normal
  dollar volume of $250,000 or more, a price of $1 or more.
- The reaction is +5% or more and under +15%.
- Bought at the **high** of the next minute that trades, within 20 minutes. Sold at the next
  session's open. Costs as the research: the auction allowance on the open and commission
  both ways (`tier(adv) + 2 × commission`).

## The question

The report's question is whether the overnight gain came back after 2020 to 2022, the years
when the public traded most after hours. The ledger answers it with new evenings only.

## Bars, set now

Read when 60 signals have settled, or on 2027-06-30, whichever comes first.

| Result | Then |
|---|---|
| Mean after costs ≥ +0.5% a trade (the research's test bar) and more than half the weeks with a signal positive | Write a small live plan (owner's decision) |
| Mean after costs ≤ 0 | Retire |
| Anything else | Keep the ledger running for another 60 signals, then decide with no further extension |

No parameter is changed during the forward test. Signals are never removed after the fact.

## Not the holdout

Long signals are recorded for evenings from 2026-12-14 on, never earlier ones. Evenings the
short ledger read before then are not re-read for the long side.
