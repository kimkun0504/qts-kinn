# The same-day leg of an earnings gap

**Verdict: closed. No cell met the bar in the search years (2010 to 2016), so the test years
were not read and the holdout was not touched.** The short side, which the plan expected to
carry the idea, makes nothing after costs: −0.26% a trade at 2× for gaps of 10% to 20% and
+0.21% for 20% or more, each positive in 3 of 7 years. The nearest miss is the long mirror on
gaps of 10% to 20% (+0.40% a trade at 2×, weekly t 2.26, 6 of 7 years), well under the +1.0%
bar. Plan: [HYPOTHESIS.md](HYPOTHESIS.md). Code: `research/claude/earnings_gap_day.py`.

77,992 earnings 8-Ks accepted from 16:00 the day before to 09:24, in $300M to $2B companies,
2005 to 2023-11-08; 6,636 met the gap and volume test; 3,916 filled.

## Search, 2010-01-04 to 2016-12-30, out at 15:30

| Cell | Signals | Filled | Gross a trade | Net at 1× | Net at 2× | Weekly t | Years positive | Bar met |
|---|---|---|---|---|---|---|---|---|
| Short, gap down 10% to 20% | 938 | 467 | +0.07% | −0.19% | −0.26% | −0.85 | 3 of 7 | no |
| Short, gap down 20% or more | 310 | 199 | +0.57% | +0.29% | +0.21% | −0.26 | 3 of 7 | no |
| Long, gap up 10% to 20% | 935 | 589 | +0.85% | +0.58% | +0.40% | 2.26 | 6 of 7 | no |
| Long, gap up 20% or more | 130 | 81 | −0.18% | −0.43% | −0.61% | −1.02 | 3 of 7 | no |

The bar, set before measuring: 150 trades, +1.0% a trade at 2×, weekly t of 2.5, 6 of 7 years.

- **Rule 201 costs the short side most of its trades.** Of 743 gap-down shorts that broke the
  5-minute low, 666 filled on a later bounce, and those trades earned close to nothing before
  costs (+0.07% and +0.57% gross). The after-hours short's same-day leg does not survive being
  entered after the open.
- **Diagnostics, net at 2×:** out at the 15:59 close −0.33% / +0.33% / +0.31% / −0.89%; out at a
  VWAP cross −0.21% / −0.50% / +0.04% / −0.39% (same cell order). No exit rescues a cell.
- The long 10% to 20% cell agrees with GPT's earlier follow-through study (+0.39% gross on
  2003 to 2016): a real but small drift that costs and a 15:30 exit leave under 0.5%.

13 trials in the family (4 cells, 8 diagnostic measurements, 1 prior). Not re-cut.
