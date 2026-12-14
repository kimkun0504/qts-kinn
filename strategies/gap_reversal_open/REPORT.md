# Report: overnight gap reversal through the opening auction

**Verdict: closed.** No cell met the search bar on 2012 to 2017; the test years (2018 to
2023-11-08) were not read. Gross, the basket earned 2 to 7 basis points a position, because
only half of the idea worked: large stocks that gapped up without an 8-K gave some of it back,
but those that gapped down kept falling. Plan and bars: HYPOTHESIS.md, committed (f59f7cc)
before any price was read. Script: `research/claude/gap_reversal_open.py`.

## Search, 2012-01-03 to 2017-12-29

Each session, long the 3 biggest relative gap-downs and short the 3 biggest gap-ups among
$2B+ stocks (a median of 300 eligible names a day), $3,300 each, entered at the open. Net in
dollars a session; t is the weekly t of daily net profit at 1×. The bar: t ≥ 3.0 and total net
above zero at 2×.

| Cell | Positions | Gross a position | Net a session 1× | Net a session 2× | t (1×) | $ a year 1× | Years positive | Verdict |
|---|---|---|---|---|---|---|---|---|
| All gaps, out at 15:30 | 8,960 | +2.1 bp | −$15.55 | −$35.35 | −2.40 | −$3,919 | 0 of 6 | no |
| All gaps, out at the close | 8,960 | +2.7 bp | −$6.77 | −$18.82 | −0.99 | −$1,707 | 2 of 6 | no |
| High attention, out at 15:30 | 8,963 | +6.7 bp | −$6.43 | −$26.03 | −0.93 | −$1,619 | 2 of 6 | no |

**The two legs, read as parts (not rules, cannot pass anything):**

| Cell | Long leg gross | Long leg t (1×) | Short leg gross | Short leg t (1×) | Short leg total at 2× |
|---|---|---|---|---|---|
| All gaps, 15:30 | −11.6 bp | −4.52 | +15.9 bp | 1.11 | −$6,936 |
| All gaps, close | −10.6 bp | −3.36 | +15.9 bp | 1.86 | +$4,785 |
| High attention, 15:30 | −2.1 bp | −2.69 | +15.6 bp | 1.20 | −$7,028 |

**Delay diagnostic (not in the family):** the first cell entered at the 09:35 minute instead
of the auction earned +3.8 bp gross a position, no less than at the open. There was no edge in
the opening print for a delay to lose.

## Why it failed

- **Gap-downs did not reverse.** In large stocks with no 8-K, the biggest relative gap-downs
  lost another 11 bp on average by 15:30. The papers' reversal is a cross-sectional average
  across all stocks; at the extreme 3 names a side, the down side behaves like news.
- **Gap-ups faded, but not by enough.** The short leg earned +16 bp gross a position. Fees,
  the 2 bp auction charge, the exit half-spread and borrow took about 10 bp at 1×, leaving
  about +5 bp; at double costs it lost in two of the three cells, and its t never reached 2.
- **The opening auction could not be checked.** The vendor's daily open equals the first
  regular trade's price on 100% of the picks, so the plan's check (open within the first
  minute's range) is true by construction and says nothing about the auction print. The
  check against quotes needs `download_quotes.py`, which is owner-only. It would not change
  the verdict: the gross edge at the vendor open is already too small.

## Trials

3 cells, 1 delay diagnostic and 6 legs read as parts: 10, all on 2012 to 2017. The round's
9-cell family now has 6 cells read, none passed. The holdout was not read.

## What would change this

Nothing on these years. A short-only gap-up fade would be a new rule, chosen after seeing
the legs here, and would need its own pre-registration and unread data. The only unread data
are 2018 to 2023 (this plan's test span) and the sealed holdout.
