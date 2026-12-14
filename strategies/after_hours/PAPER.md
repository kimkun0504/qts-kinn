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

## Addition, 2026-12-14: the fills beside the rule

Written the same day, after the tick check ([FILLS.md](FILLS.md)) and before the first long
evening was read. The rule and the bars above are unchanged. Beside every long signal the
ledger now also records what the tick check measured:

- **The ask at the reading:** the last two-sided national quote at or before the reading
  minute (Massive's quotes), its size, and its cost over the price the rule assumes (the next
  minute's high). The tick sample put that cost at +0.76% on average.
- **Bought at the ask:** the same trade with the ask as its price, after the same costs.
- **An opening cross the next morning:** whether the open had an opening print (conditions 17
  or 25) between 09:25 and 09:35. The sample found one on 88.5% of mornings; without one the
  sale at the open is in the continuous market, at a cost not charged here.

At the reading the ledger reports both means. The bars are judged on the rule as written; the
owner decides with the figure at the ask beside it, since that is the price an order would
have paid.

## Addition, 2026-12-14: corrections from the staff review

Made the day the forward test began, before any evening of the long side was read.

- **Normal dollar volume** is now the median close × volume of the 20 sessions before the
  evening, the research's `adv20_prev` and the other ledgers' figure. The tool had used the mean
  of the volume-weighted price × volume, which moved the $250,000 screen and the cost tier.
- **Early closes** (the day before Independence Day, the day after Thanksgiving, Christmas Eve)
  are not read: the rule takes 16:00 as the close, so on a 13:00 close it would read after-hours
  trades as the session's. The tool prints the evening as skipped. 2026-12-24 is one.
- **An empty quotes answer** is asked again on the next two runs before the ledger records that
  there was no quote, so a vendor's delay is not kept as "no quote".
- **An evening not yet over** (before 20:00 New York time) is refused with `--day`, as it already
  was by default.
