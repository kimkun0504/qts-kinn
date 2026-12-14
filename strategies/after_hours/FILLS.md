# After hours, the long side: the fills, from ticks

Written 2026-12-14, after the long side passed its holdout run and before any tick of this
sample has been downloaded or read. Decision 0017 asks for fills confirmed against real trades
before paper trading. The holdout run bought at the high of the entry minute and sold at the
official open, both from bars. This checks both against the NBBO quotes and trades.

## The sample

200 entries drawn at random (seed 0) from the long cell's entries of 2015-01-02 to 2023-10-20
(`configs/fills_sample.yaml`, a scratch run on years the research has read). The holdout's
own entries cannot be sampled: the tick download refuses holdout dates, as it did for the
earnings rule. For each entry, two windows of quotes and trades:

- **Entry**, the evening of the report: from ten minutes before the reading (30 minutes after
  the SEC accepted the 8-K, no earlier than 16:30) to two minutes after the entry minute.
- **Exit**, the next morning: 09:25 to 09:32.

Fetched by the owner with `tools/owner/download_quotes.py` from
`<data>/quotes_sample/after_hours_long/windows.csv`. Measured by
`research/claude/after_hours_fills.py measure`.

## What is measured

The order the rule implies: at the reading, a marketable buy of about $2,000. It pays the
national best ask at that moment. Against the rule's price (the high of the entry minute):

1. **Entry cost**: the best ask at the reading against the entry minute's high,
   `ask / paid − 1`. Negative means the rule's price was harsher than the quote.
2. **A quote to trade against**: a two-sided, uncrossed national quote at the reading.
3. **Depth**: whether the ask's size covered $2,000 (reported, not part of the bar).
4. **Exit**: whether the next morning has an opening cross (conditions 17 or 25), and the
   cross against the midpoint 30 seconds after 09:30, for a seller.

Reported for all 200 and apart for entries in a minute with under $5,000 traded.

## Bars, set now

| | Bar |
|---|---|
| A two-sided quote at the reading | 90% of entries or more |
| Entry cost, mean | +0.50% or less |
| Entry cost, median | 0% or less |
| An opening cross the next morning | 90% of exits or more |
| The cross against the midpoint, for a seller, mean | no worse than the auction allowance the rule charged (by tier) |

**All five met: the fills are confirmed** for the rule as modelled, and the holdout result
stands as measured. **Any missed:** the holdout's +1.99% is re-priced with the measured mean
cost added to every trade (arithmetic on the recorded trades, not another holdout run), and
the long side goes to paper trading only if that re-priced figure still clears +1.0% a trade
at 2x (decision 0017).

## Limits, known now

- The sample is 2015 to 2023; holdout-year fills are not measured. After-hours liquidity was
  rising over those years, so older entries, if anything, overstate the cost.
- A quote is not a fill: a $2,000 buy at the ask can still miss if the ask moves first. The
  paper ledger, and then small real orders, answer that.
