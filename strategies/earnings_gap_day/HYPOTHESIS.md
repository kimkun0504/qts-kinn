# Hypothesis: the same-day leg of an earnings gap

Written 2026-12-12, before any measurement. The owner asked for the plan in the note
"Intraday strategies worth backtesting" (pick 2) once the gap-filtered breakout failed its
validation (strategies/intraday_momentum/REPORT.md, 2026-12-12).

## Rationale

Prices keep moving in the direction of an earnings surprise, more so in small companies with
little coverage. The after-hours short ($300M to $2B, down 15% or more after hours on results)
earned more when bought back at 15:30 the next day than at the open in every period, which is
the move from the open to 15:30 on the gap day. Results are the one kind of news Kinn found
still moving after the first minutes. The short search found no continuation from the next
open over 5 to 15 sessions, so any edge is the same day only, which is what this rule holds.

## The rule

- **Event:** a Form 8-K (not an amendment) listing item 2.02, accepted by the SEC from 16:00 on
  the session before D to 09:24 on D (SEC times, `research/claude/sec_times.py`, as in the
  after-hours study).
- **Company, known before the open of D:** listed common stock; market value at the prior
  session $300M or more and under $2B; prior close $5 or more; mean dollar volume of the prior
  20 sessions $1M or more; 14 prior sessions on record and no split in them or on D.
- **Gap:** the first regular-session price (09:30 to 09:44) against the prior close.
- **Volume:** first-5-minute volume at least 3 times the stock's mean first-5-minute volume over
  the prior 14 sessions (the same measure as the breakout).
- **Short (gap down 10% or more):** from 09:35, the first minute that trades below the
  5-minute low triggers. Rule 201 is in force on every one of these (the stock opened 10% or
  more down), so the short is a sell limit at the 5-minute low, resting from the trigger, filled
  at that price at the first later minute that trades at least one cent above it, and only
  before 15:30. No fill, no trade.
- **Long (gap up 10% or more), the mirror:** from 09:35, a stop at the 5-minute high, filled at
  the level or the minute's open if worse, before 15:30.
- **Exit:** the open of the 15:30 minute (the first minute at or after 15:30). No stop.
  Reported beside it, as diagnostics only: the 15:59 close, and the first one-minute close back
  across VWAP (out at the next open). The worst point of each trade is recorded.

## Cells, set now (4)

Short and long × gap of 10% to under 20%, and 20% or more.

## Costs

$4,000 a position, shares rounded down. Fees from `ibkr_pro_tiered` (commission, clearing,
pass-through, CAT, SEC fee and FINRA TAF on sells; the remove-liquidity fee on marketable
orders, none on the resting short). Slippage from the breakout's 605 development trades with
ticks, by price ($5–20 / $20–50 / $50–100 / over $100), in basis points: long entry, one second
after the trigger, 13.7 / 9.9 / 7.8 / 13.6; exit half-spread 8.5 / 4.6 / 4.0 / 5.2; the resting
short pays none at entry. A flat borrow allowance of 0.1% of the position on every short. At 2×
the slippage is doubled (fees and borrow are not). Returns are net dollars over the position.

## Periods and the reading, set now

- **Search: 2010-01-04 to 2016-12-30.** A cell goes forward only with all of: 150 trades or
  more; mean net at 2× of +1.0% a trade or more; weekly t of 2.5 or more (the mean of weekly
  mean returns over its standard error, net at 2×); net at 2× positive in 6 of the 7 years.
- **Tests, once each, only for a cell that went forward: 2005-01-03 to 2009-12-31 and
  2017-01-03 to 2023-11-08.** It passes only if mean net at 2× is positive in both.
- A cell that passes both goes to the owner: a tick sample of about 200 signals (the owner's
  download) before the short side's fills are believed, then the owner's decision on the
  holdout, which stays sealed. If no cell goes forward, the test years are not read and the
  family is closed.

## Risks

Few trades (roughly 30 to 80 a year in all), so a few years swing the result. Rule 201 fills
come on bounces and may select the stocks that recover. Borrow is not on disk. The
after-hours study already read these events with a different window, and GPT's follow-through
study (long, gap up 10%+, $50M to $2B, bought at 09:45, held to the close, 2003 to 2016) earned
+0.39% gross and was parked, which is a warning for the long cells.

## Trials

4 cells, plus 2 diagnostic exits on each (8 measurements): 12, and 1 prior trial: 13 in the
family.
