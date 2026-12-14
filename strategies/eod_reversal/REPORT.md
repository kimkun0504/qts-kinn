# Report: end-of-day reversal

**Verdict: closed.** No cell met the search bar on 2010 to 2016; the test years were not read.
The losers do bounce from 15:30 to the close, but by about 3 basis points a trade, and fees
alone cost about 6. Plan and bars: HYPOTHESIS.md, committed (f59f7cc) before any price was read.
Script: `research/claude/eod_reversal.py` on the shared inputs of `round2_data.py`.

## Search, 2010-01-04 to 2016-12-30

Each cell is $20,000: the 5 biggest losers from the prior close to 15:00 in a size band, bought
at the 15:30 minute's high, sold at the checked close. Net in dollars a session; t is the
weekly t of daily net profit at 1×. The bar: t ≥ 3.0 and total net above zero at 2×.

| Cell | Trades | Gross a trade | Net a session 1× | Net a session 2× | t (1×) | $ a year 1× | Years positive | Verdict |
|---|---|---|---|---|---|---|---|---|
| $2B and up | 8,739 | +3.2 bp | −$23.09 | −$52.47 | −10.3 | −$5,819 | 0 of 7 | no |
| $300M to $2B | 8,737 | +3.5 bp | −$32.67 | −$72.13 | −11.6 | −$8,233 | 0 of 7 | no |
| Under $300M | 0 | — | $0 | $0 | — | $0 | 0 of 7 | no |

Every year of both traded cells lost money at 1×. By year, $2B and up: −5,598, −4,607,
−6,675, −5,778, −5,161, −4,680, −8,191.

**Beside it (not in the family, cannot pass anything):** with the fill at the 15:30 open plus
the platform's stated half-spread (2 to 5 bp) instead of the bar's high, the cells still lose
−$13.76 and −$22.36 a session (t −6.1 and −7.7).

## Why it failed

- **The edge is real but tiny.** Gross, 15:30 open to the close, the losers earned +3.2 bp a
  trade in large stocks and +3.5 bp in mid-size ones (a naive t of about 3.0 to 3.6 over some
  8,700 trades each). That matches the paper's few basis points a day.
- **The costs are several times larger.** IBKR's fees on a $4,000 round trip in a $15 to $30
  stock are about 4 to 8 bp; the bar's high averaged 8.8 bp (large) and 10.8 bp (mid) above
  the 15:30 open. Even the half-spread fill leaves fees alone above the gross edge.
- **The under-$300M cell barely exists.** The doc's $10M-a-day floor leaves a median of 13.5
  eligible stocks under $300M; the cell traded on 294 of 5,015 sessions in 2003 to 2023 and on
  none in 2010 to 2016. The paper's money sits in small stocks that the floor excludes.

## Checks the plan asked for

- **Official close.** The vendor's daily close lay within the 15:59 to 16:05 prints for 93%
  and 92% of the search trades (77% to 99% by year over 2003 to 2023, lowest before 2010);
  the rest used the 15:59 close.
- **Is it all in the under-$300M cell?** That cell had no trades in the search years, so the
  question cannot be answered here.
- **Not modelled:** ex-dividend days count as drops (a dividend is not added back to the prior
  close). They are a small share of the losers and cannot move a 3 bp edge past 15 bp of cost.

## Trials

3 cells and 3 fill diagnostics: 6, all on 2010 to 2016. The round's 9-cell family now has 3
cells read, none passed. The holdout was not read.

## What would change this

A cost per round trip under about 3 bp, which needs much larger positions (commission floors)
and fills at the open of the 15:30 minute without crossing the spread. Neither fits a $20,000
account.
