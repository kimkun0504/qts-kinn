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

## Result (2026-12-14)

The owner downloaded the ticks (800 of 800 files); `after_hours_fills.py measure` read them.
200 entries and their exits, drawn from scratch run `20261214T150218Z_claude_after_hours_2e08c46d`.

| | All 200 | Thin minute (52) | Not thin (148) | Bar | |
|---|---|---|---|---|---|
| Two-sided quote at the reading | 92.5% | 92.3% | 92.6% | 90%+ | met |
| Entry cost, mean | **+0.76%** | +0.89% | +0.72% | +0.50% or less | **missed** |
| Entry cost, median | **+0.20%** | +0.73% | 0.00% | 0% or less | **missed** |
| Spread at the reading, median | 1.31% | 1.75% | 1.12% | | |
| Ask good for $2,000 | 84% | 63% | 91% | | |
| Opening cross next morning | **88.5%** | 80.8% | 91.2% | 90%+ | **missed** |
| Cross against the midpoint, mean | +0.09% | −0.02% | +0.13% | allowance 0.08% | met |

**Three of five missed, so the holdout is re-priced** as written above: the measured mean cost,
+0.76%, is taken off every one of its 522 trades (arithmetic on the recorded trades).

| Holdout, re-priced | 1x | 2x |
|---|---|---|
| A trade, mean (median) | +1.23% (+1.10%) | **+1.15%** (+1.01%) |
| Weekly t | 1.83 | 1.64 |
| Twelve-month windows | +1.86%, +1.18%, +0.68% | |

+1.15% at 2x clears the +1.0% of decision 0017, so by the rule written here the long side goes
to paper trading. Two things the owner should weigh against that:

- The weekly t falls to 1.83, under the 2.5 the holdout bar asked for, and each holdout year is
  smaller than the one before.
- One exit in nine has no opening cross; those sell in the open market at a cost not yet charged.

## Against holding SPY, 2005 to October 2023 (research years)

`research/claude/after_hours_vs_spy.py` on scratch run `20261214T150617Z_claude_after_hours_1982c587`
(config `history`, the same rule on every research year: 2,170 trades, +0.71% at 1x, t 5.09).
With the measured +0.76% entry cost taken off every trade, **the long side made −0.05% a trade
over those 19 years**: nothing. On an account of $20,000 (ten $2,000 trades, the most on any one
evening) it lost $2,227 in total, against +$31,361 for the same $20,000 left in SPY (price only).
It was up in 2008 (+2.5% against −38%), 2011 and 2018, but lost 14% to 19% a year in 2020 to 2022,
including −1.66% a trade in the 2022 bear market and −3.56% in the Covid crash. Its trades move
with the market overnight (correlation 0.19 with SPY's same night, beta 1.4): it is not a hedge.

The holdout's three years (+1.23% a trade re-priced) are the best stretch of its record, not a
typical one. The paper ledger is the test of which of the two the next years look like.

## A note on the rule's base price (staff review, 2026-12-14)

The rule's reaction and its return are measured from `base`, the close of the last minute bar
at or before 16:00. The 16:00 bar runs 16:00:00 to 16:00:59, so it can hold after-hours prints
as well as the closing cross: on the pre-seal history run (2,170 trades) `base` differs from
the official close by more than 0.5% on 11.6% of trades and by more than 2% on 4.0%. Anchoring
the same trades on the official close instead gives +0.742% a trade against +0.709% as booked,
so the shortcut does not flatter the result. The research, the frozen lead rule and the holdout
all use `base`, so it is left as it is: changing it is a new rule and a new trial. The paper
ledger measures the trade from the price it paid (`next_open / entry`), which does not depend
on `base` for its return, only for which signals qualify.
