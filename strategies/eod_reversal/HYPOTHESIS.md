# Hypothesis: end-of-day reversal, buy the day's losers at 15:30, sell in the closing auction

Written 2026-12-12, before any price is read for it. Plan 1 of the owner's doc "Intraday
candidates, round 2" (https://claude.ai/artifact/U6PbE1mTug2GTW1JwXWRNG), ranked first. The doc
was written from Kinn's notes; this file fixes every detail the doc leaves open. Where it had
to choose, the choice is marked **(choice)**.

## Rationale

Stocks that are down most from the prior close to 15:00 tend to rise from 15:30 to the close:
Baltussen, Da and Soebhag, End-of-Day Reversal (2026), 3.6 bp a day value-weighted, more in
small stocks, still present in the 2010s and 2020s. Long only, so Rule 201 and borrow do not
matter, and it exits in the closing auction, the cheapest place to trade.

## Prior looks

Kinn's intraday rebound family bought 10%+ intraday drops in small stocks (about 2,300 trials
and variants, parked). Nothing in the repository has bought the whole cross-section's losers
late in the day and exited in the closing auction. About 6,400 intraday trials have been run
on these years in all, which is why the bar below is a t of 3.0.

## The rule

Each session D from 2003-09-10 to 2023-11-08 with a 15:30 minute (early closes are skipped):

- **Universe:** panel rows of D with a common-stock category, prior close $5 or more, 20-day
  median dollar volume (`adv20_prev`) $10M or more, a prior market value, no split on D, 20 or
  more prior sessions, and at least one regular-session trade from 14:30 to 14:59.
- **No news (choice):** no 8-K of any item (earnings releases included) accepted by the SEC
  from 16:00 on the session two before D through 15:00 on D. This is "no earnings or 8-K that
  day or the day before", using the SEC acceptance times already on disk.
- **Signal:** the last regular-session trade at or before 15:00 (the close of the last minute
  from 14:30 to 14:59) against the prior close (the panel's split-adjusted prior close).
- **Size bands:** prior market value $2B and up; $300M to $2B; under $300M.
- **Selection:** within a band, rank the day's names by the signal. The bottom decile is
  floor(n/10) names; buy the min(5, floor(n/10)) names with the lowest signal (5 whenever the
  band has 50 or more names; no trade if it has fewer than 10).
- **Entry at 15:30:** the first minute bar from 15:30 to 15:34. The fill is that bar's
  **high** (the doc: "the 15:30 minute's ask or the bar's high, whichever the data allows";
  there are no quotes for the cross-section, so the high). $4,000 a name, shares rounded down.
  A name with no trade from 15:30 to 15:34 is skipped and not replaced.
- **Exit:** market-on-close at the **checked close**: the vendor's daily close for D when it
  lies within the range traded from 15:59 to 16:05; otherwise the close of the last regular
  minute at or before 15:59 (choice, as in close_momentum).

## Costs

- Fees from `ibkr_pro_tiered`: commission $0.0035 a share ($0.35 minimum) on both legs,
  clearing, pass-through and CAT; the remove-liquidity fee on the 15:30 buy; the auction fee
  ($0.0010) on the closing sale; SEC fee and FINRA TAF on the sale.
- Slippage at 1×: the fill at the bar's high against the bar's open (high − open, already in
  the price). No slippage on the market-on-close sale; the closing print is the fill.
- **2× (choice): every cost doubled**: fees, commission and the high − open slippage (the fill
  becomes open + 2 × (high − open)). The doc and the owner ask for "net profit at double
  costs"; doubling slippage alone would leave the closing leg untouched.

## Cells, fixed now: 3

The three size bands. Each is its own $20,000 rule (5 × $4,000). This idea's cells are 3 of
the round's 9.

## Measures (choice)

- **Daily net profit:** dollars per session, sessions with no trade count as zero.
- **t:** the weekly t-statistic of daily net profit at 1× (mean of the weekly means of daily
  profit over its standard error, `swing_earnings.weekly`).
- **Holm:** the round has 9 cells. A two-sided p at t = 3.0 is 0.0027, and 9 × 0.0027 = 0.024,
  so any cell with t ≥ 3.0 also passes Holm at 5% across the 9, whatever its rank. The working
  bar is t ≥ 3.0.

## Spans and the pass bar, set now

- **Search: 2010-01-04 to 2016-12-30.** A cell goes forward only with t ≥ 3.0 at 1× and total
  net profit above zero at 2×.
- **Test, read once and only for cells that went forward: 2003-09-10 to 2009-12-31 and
  2017-01-03 to 2023-11-08.** A cell passes only with all of:
  1. in each test span, t ≥ 2.0 at 1× and total net profit above zero at 2×;
  2. 15 or more of the 21 calendar years 2003 to 2023 with net profit above zero at 1×
     (the doc's "about 70%"; 70% of 21 is 14.7);
  3. net profit at 1× of $2,000 a year or more on 2017-01-03 to 2023-11-08.
- A cell that fails stays failed. No re-cuts, no second set of parameters on these years.
- Only one frozen rule from the whole round goes to the sealed holdout, and only by the
  owner's hand. Nothing here reads it.

## Reported beside it, not chosen among (cannot pass anything)

- Gross return a trade (15:30 open to the checked close, no costs).
- **Fill diagnostic:** entry at the 15:30 open plus the platform's stated half-spread
  (`ibkr_pro_tiered`: 2 bp at $50M a day, 5 bp at $10M), in place of the bar's high.
- How often the vendor close passed the check, by period.
- The doc's check "whether the edge is all in the under-$300M cell" is read from the cells.

## Risks

An edge of a few basis points against a cost of a few basis points; the bar's high is a
pessimistic fill for a market order sent at 15:30:00. The under-$300M cell is where the
paper's money sits and where fills are least sure. The official close in the vendor's daily
bars has disagreed with the closing prints before (closing bids, close momentum).

## Trials

3 cells and 3 fill diagnostics: 6.
