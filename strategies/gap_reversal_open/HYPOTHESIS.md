# Hypothesis: overnight gap reversal, entered in the opening auction

Written 2026-12-12, before any price is read for it. Plan 2 of the owner's doc "Intraday
candidates, round 2" (https://claude.ai/artifact/U6PbE1mTug2GTW1JwXWRNG). The doc was written
from Kinn's notes; this file fixes every detail the doc leaves open. Where it had to choose,
the choice is marked **(choice)**.

## Rationale

Stocks that rose most overnight relative to other stocks tend to give it back during the day,
and the reverse for fallers: Della Corte, Kosowski and Wang (2015); Berkman, Koch, Tuttle and
Zhang (2012), strongest in high-attention stocks. Most of the profit comes right at the open,
so the plan enters in the opening auction, where it is paid for supplying liquidity.

## Prior looks

Kinn's gap work traded single big movers after 09:30: the premarket fade (81 cells), the
opening-gap reclaim (GPT, large gap-downs), the breakout's gap filter. None traded a
market-neutral basket of ordinary gaps in large stocks through the opening auction.

## The rule

Each session D from 2012-01-03 to 2023-11-08:

- **Universe:** panel rows of D with a common-stock category, prior market value $2B or more,
  prior close $10 or more, `adv20_prev` $20M or more, no split on D, 21 or more prior sessions.
- **No news:** no 8-K of any item (earnings included) accepted from 16:00 on the prior session
  through 09:24 on D (SEC acceptance times on disk).
- **Not down 10% (Rule 201, choice):** drop a name if its prior session closed 10% or more
  below the close before it (Rule 201 in force on D), or if any print from 04:00 to 09:24 on
  D is 10% or more below the prior close.
- **A premarket price:** at least one trade from 04:00 to 09:24; the **09:25 price** is the
  close of the last such minute.
- **Signal:** the 09:25 price against the prior close, minus the mean of that gap over the
  day's universe. (Subtracting the mean does not change the ranks.) A day needs 20 or more
  names in the universe, else no trade.
- **Positions:** long the 3 lowest relative gaps, short the 3 highest, about $3,300 each
  (shares rounded down at the fill).
- **Entry:** market-on-open at the **checked open**: the vendor's daily open for D when it
  lies within the range of the first regular minute (09:30 to 09:34); otherwise that minute's
  open (choice). A name with no trade from 09:30 to 09:34 is skipped and not replaced.
- **Exit at 15:30:** a marketable order at the open of the first minute from 15:30 to 15:34,
  less the platform's stated half-spread (`ibkr_pro_tiered`: 2 bp at $50M a day, 5 bp at
  $10M) against the trade. With no trade from 15:30 to 15:34, the checked close.
- **Exit at the close:** market-on-close at the checked close (as in eod_reversal: the
  vendor's daily close when it lies within the range traded 15:59 to 16:05, else the last
  regular minute's close at or before 15:59).

## Cells, fixed now: 3

1. All gaps, exit at 15:30.
2. All gaps, exit at the close.
3. High-attention gaps, exit at 15:30: the universe cut to its top fifth by the prior
   session's volume over the mean volume of the 20 sessions before that (the Berkman group);
   then the same 3 longs and 3 shorts.

These are 3 of the round's 9 cells.

## Costs

- Fees from `ibkr_pro_tiered` on both legs: commission, clearing, pass-through, CAT; the
  auction fee at the open (and at the close in cell 2); the remove-liquidity fee on 15:30
  exits; SEC fee and FINRA TAF on every sale (short entries and long exits).
- **Opening-auction impact:** 2 bp of the entry value on every name, long and short.
- **Half-spread** on 15:30 exits, as above. None on auction fills.
- **Borrow:** 1% a year on the short value, one day (1%/252), a placeholder; no borrow data
  is on disk.
- **2× (choice): every cost doubled** (fees, commission, impact, half-spread, borrow).

## Measures (choice)

As in eod_reversal: daily net profit in dollars, sessions with no trade count as zero; t is
the weekly t-statistic of daily net profit at 1×; t ≥ 3.0 also passes Holm at 5% across the
round's 9 cells (9 × 0.0027 = 0.024).

## Spans and the pass bar, set now

Premarket prints are thin before about 2015, so one test span.

- **Search: 2012-01-03 to 2017-12-29.** A cell goes forward only with t ≥ 3.0 at 1× and total
  net profit above zero at 2×.
- **Test, read once and only for cells that went forward: 2018-01-02 to 2023-11-08.** A cell
  passes only with all of:
  1. t ≥ 2.5 at 1× and total net profit above zero at 2× in the test span;
  2. 9 or more of the 12 calendar years 2012 to 2023 with net profit above zero at 1×;
  3. net profit at 1× of $2,000 a year or more on 2018-01-02 to 2023-11-08.
- A cell that fails stays failed. The holdout stays sealed; only the owner opens it.

## Reported beside it, not chosen among (cannot pass anything)

- Gross return a day (no costs).
- The long and the short leg of each cell, separately (the doc: if many shorts were hard to
  borrow, the long side alone has to pass; there is no borrow data to say how many).
- **Delay diagnostic, not in the family:** cell 1 entered at the open of the 09:35 minute with
  the half-spread instead of the auction, to see how fast the edge decays.
- How often the vendor open passed the check. The doc's check against auction prints in
  quotes needs `download_quotes.py`, which is owner-only; it is not run here.

## Risks

The edge sits in the opening print, and whether the vendor's daily open is the auction price
cannot be confirmed from bars alone. Premarket trading was thin in 2012 to 2014. Shorts in a
market-neutral book need locates that are not modelled.

## Trials

3 cells, 1 delay diagnostic, and the 6 legs read as parts: 10.
