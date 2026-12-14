# Hypothesis: daytime anomaly basket (profitability, low volatility, low issuance)

Written 2026-12-12, before any price is read for it. Plan 3 of the owner's doc "Intraday
candidates, round 2" (https://claude.ai/artifact/U6PbE1mTug2GTW1JwXWRNG). The doc was written
from Kinn's notes; this file fixes every detail the doc leaves open. Where it had to choose,
the choice is marked **(choice)**.

## Rationale

Several well-known anomalies earn their return during the trading day and lose some of it
overnight: Lou, Polk and Skouras (2019); Bogousslavsky (2021). Daytime alphas ran about 1% to
2% a month for profitability, low volatility and low share issuance, 1993 to 2013, microcaps
excluded. Holding only from 09:45 to 15:30 skips the overnight drag and the last half hour,
where Bogousslavsky finds these anomalies reverse.

## Prior looks

Kinn has never used fundamentals inside the day. The swing search used 20-day overnight and
daytime return sums as features for 5- to 15-session holds; asset_growth used fundamentals
for multi-day holds.

## The rule

- **Rebalance day R:** the first session of each calendar month. Names are chosen on R with
  what was known before R's open and kept for every session of that month.
- **Universe on R:** panel rows with a common-stock category, prior market value $2B or more,
  prior close $10 or more, `adv20_prev` $20M or more, 61 or more prior sessions.
- **Score inputs on R (point in time, Sharadar SF1, "as reported" trailing-twelve-month rows
  `ART`, joined on the Sharadar ticker, only rows with `datekey` before R):**
  - **Return on equity** (high good): net income to common (`netinccmnusd`) over equity
    (`equityusd`) of the latest row; equity must be positive (choice).
  - **Volatility** (low good): standard deviation of the 60 daily close-to-close returns
    before R, from the panel; all 60 must exist.
  - **Change in shares** (low good, choice): ln of the latest row's basic shares
    (`sharesbas`) over the basic shares of the row whose report period is 350 to 380 days
    earlier, the earlier count multiplied by every split ratio (Kinn's split table) dated
    after that earlier row's `datekey` and up to the latest row's `datekey`.
  - **Accruals** (low good): (net income to common − operating cash flow `ncfo`) over total
    assets, latest row; assets must be positive.
- **Score:** the mean of the four cross-sectional percentile ranks on R, each oriented so
  that higher is better, among names with all four.
- **Positions:** long the 3 highest scores, short the 3 lowest, about $3,300 each, opened
  every session and closed the same session.
- **Entry 09:45:** a marketable order at the open of the first minute from 09:45 to 09:49,
  plus the platform's stated half-spread against the trade (`ibkr_pro_tiered`: 2 bp at $50M a
  day, 5 bp at $10M, by the day's `adv20_prev`). A name with no trade then is skipped that day.
- **Exit 15:30:** a marketable order at the open of the first minute from 15:30 to 15:34, less
  the half-spread; with no trade then, the checked close (as in eod_reversal).
- Days with no 15:30 minute (early closes) are skipped.

## Cells, fixed now: 3

1. Long-short.
2. Long only (the 3 longs).
3. Long-short, skipping the first and the last session of each month.

These are 3 of the round's 9 cells.

## Costs

- Fees from `ibkr_pro_tiered` on all four orders a name a day: commission, clearing,
  pass-through, CAT, the remove-liquidity fee; SEC fee and FINRA TAF on every sale.
- Half the spread at 09:45 and at 15:30, as above.
- Borrow on shorts at 1% a year, one day (1%/252), a placeholder.
- **2× (choice): every cost doubled.**

## Cheap first look, before any full run

Gross (no costs, no half-spread) return of cell 1 on 2010-01-04 to 2016-12-30: each session,
the mean return of the 3 longs minus the mean return of the 3 shorts, 09:45 open to 15:30 open;
averaged over sessions. **If it is under 5 bp a day, the plan stops there, counted as one
trial, and nothing else is read.**

## Measures (choice)

As in eod_reversal: daily net profit in dollars, sessions with no trade count as zero; t is
the weekly t-statistic of daily net profit at 1×; t ≥ 3.0 also passes Holm at 5% across the
round's 9 cells.

## Spans and the pass bar, set now (as Plan 1)

- **Search: 2010-01-04 to 2016-12-30.** A cell goes forward only with t ≥ 3.0 at 1× and total
  net profit above zero at 2×.
- **Test, read once and only for cells that went forward: 2003-09-10 to 2009-12-31 and
  2017-01-03 to 2023-11-08.** A cell passes only with all of:
  1. in each test span, t ≥ 2.0 at 1× and total net profit above zero at 2×;
  2. 15 or more of the 21 calendar years 2003 to 2023 with net profit above zero at 1×;
  3. net profit at 1× of $2,000 a year or more on 2017-01-03 to 2023-11-08.
- A cell that fails stays failed. The holdout stays sealed; only the owner opens it.

## Risks

It trades both legs every day: about 24 orders a day, so the commission floor alone is about
$2,100 a year. The published numbers end in 2013. Three names a side is a concentrated book.
Share counts across splits are the weakest input.

## Trials

The cheap look: 1. If it clears 5 bp, 3 cells more: 4.
