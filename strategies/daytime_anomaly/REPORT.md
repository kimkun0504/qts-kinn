# Report: daytime anomaly basket

**Verdict: closed.** The cheap first look cleared its bar, and no cell met the search bar on
2010 to 2016; the test years were not read. The anomalies do earn during the day (+14 bp a
day long-short before costs, t about 3.5), but opening and closing six positions every day
costs about 11 bp a position, more than the 7 bp each earns. Plan and bars: HYPOTHESIS.md,
committed (f59f7cc) before any price was read. Script: `research/claude/daytime_anomaly.py`.

## The cheap first look, 2010-01-04 to 2016-12-30

Gross return of the long-short cell, 09:45 open to 15:30 open, no costs, 1,748 sessions:

| | bp a day |
|---|---|
| Long-short (mean long − mean short) | **+13.99** (standard error 4.05) |
| The 3 longs | +4.38 |
| The 3 shorts | −9.61 |

The bar was 5 bp a day, so the plan went on to the full search.

## Search, 2010-01-04 to 2016-12-30

About $3,300 a name, opened at 09:45 and closed at 15:30 every session, with the platform's
stated half-spread (2 bp at $50M a day, 5 bp at $10M) on each side, IBKR fees on all four
orders and borrow on shorts. Net in dollars a session; t is the weekly t of daily net profit
at 1×. The bar: t ≥ 3.0 and total net above zero at 2×.

| Cell | Positions | Gross a position | Net a session 1× | Net a session 2× | t (1×) | $ a year 1× | Years positive | Verdict |
|---|---|---|---|---|---|---|---|---|
| Long-short | 10,419 | +7.0 bp | −$7.43 | −$28.43 | −1.95 | −$1,873 | 2 of 7 | no |
| Long only | 5,189 | +4.4 bp | −$4.38 | −$12.94 | −3.08 | −$1,104 | 0 of 7 | no |
| Long-short, no first or last day | 9,429 | +6.8 bp | −$7.06 | −$26.05 | −1.87 | −$1,778 | 1 of 7 | no |

## Why it failed

- **The gross edge is real and too small for a daily round trip.** +7 bp a position a day
  before costs. A round trip costs about 11 bp a position at 1×: about 4 to 10 bp of
  half-spread and about 4 bp of fees, mostly IBKR's $0.35 minimum on small orders. The doc
  expected this: "at about 24 orders a day the commission floor alone is roughly $2,100 a
  year."
- **The short side carries it.** The volatile, loss-making, share-issuing names fell 9.6 bp
  during the day; the steady profitable ones rose 4.4 bp. Long only is too small to pay its
  own fees.

## Notes

- The early test span would have started in January 2004, not September 2003: the 60-day
  volatility needs 60 sessions of daily bars, which start on 2003-09-10. It was not read.
- Share counts are adjusted for splits between the two filings; a few extreme changes (up to
  a factor of 20) remain and only move a name's rank in one of four inputs.

## Trials

The cheap look and 3 cells: 4, all on 2010 to 2016. With this, all 9 of the round's cells
have been read and none passed. The holdout was not read.

## What would change this

Costs per position under about 5 bp, which needs positions several times larger (the
commission minimum and fees fall as a share of the order) and passive fills. The same scores
held for weeks rather than reopened daily would be a different, multi-day strategy, closer to
asset_growth than to an intraday trade; it would need its own plan and unread data.
