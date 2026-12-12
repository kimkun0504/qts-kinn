# Hypothesis: intraday momentum and VWAP

Written 2026-11-16 00:25 ET, before any measurement. Owner's direction after the rebound family
was parked: momentum and VWAP, intraday only.

## Rationale

A move that starts on unusual volume tends to continue for the rest of the session: news is
absorbed over hours, and large orders are worked through the day. The other side is whoever
fades the first move too early. This is the opposite bet to the rebound, and it does not need
the first second after an event: the rules below act on bar closes or on resting stop orders.

Three published rule sets are tested as written, not invented here. All three come from the
same authors (Zarattini, Aziz, Barbon), one of whom runs a trading school, and an independent
replication of the VWAP paper found a Sharpe near 0.7 out of sample against the 2.1 reported.
The development years here (2003 to 2016) come before two of the three papers' samples, so
this is mostly an out-of-sample test of their claims.

## The rules

**A. Opening range breakout on stocks in play** ("A Profitable Day Trading Strategy for the
U.S. Equity Market", 2024; their sample 2016 to 2023).

- Universe each day: first regular-session price above $5; mean daily volume of the prior 14
  sessions at least 1,000,000 shares; mean true range of the prior 14 sessions above $0.50; no
  split in those sessions.
- In play: volume in the first 5 minutes at least equal to the stock's mean first-5-minute
  volume over the prior 14 sessions. The 20 highest ratios each day are the candidates.
- Direction: first 5 minutes closed above their open: long only. Below: short only.
- Entry: a stop order at the high of the first 5 minutes (long) or the low (short), live from
  09:35.
- Exit: a stop 10% of the 14-day mean true range from the entry, otherwise the close.

**B. VWAP trend** ("VWAP: The Holy Grail for Day Trading Systems", 2023; QQQ, 2018 to 2023).
Long while the one-minute close is above the session's volume-weighted average price, short
while below, flat at the close. Trades at the next bar's open.

**C. Noise-area momentum** ("Beat the Market", 2024; SPY, 2007 to 2024). For each time of day,
the noise is the mean absolute move from the open to that time over the prior 14 sessions. At
each half hour from 10:00, a price above the open (or the prior close, whichever is higher)
plus the noise is a long; below the mirror level is a short. A long is closed when the price
falls under the higher of that level and VWAP, and the reverse for a short. Flat at the close.

## Variants measured (10 trials, counted against the family)

| | Variant |
|---|---|
| A1 | A as written, long and short |
| A2 | A, long side only (the engine is long only today) |
| A3 | A with a 15-minute opening range |
| A4 | A1 with a VWAP exit in place of the fixed stop: out when a one-minute close crosses VWAP |
| B1, B2 | B on QQQ: long and short; long only (flat below VWAP) |
| B3, B4 | B on SPY: long and short; long only |
| C1, C2 | C on SPY; on QQQ |

## Sizing and costs

- $20,000 margin account, no compounding. The $25,000 day-trading minimum was abolished on
  2026-06-04, so an account this size can day trade on margin; a broker may still phase the
  new intraday margin rules in.
- A: $4,000 a position, up to 20 at once (4 times the account, the intraday limit). B and C:
  one $20,000 position.
- Commission $0.0035 a share, $0.35 minimum an order. Slippage at 1×: 5 basis points a side
  for A (stop orders in fast stocks), half a cent a share for B and C. Reported at 1×, 2× and,
  for A, 4×.
- Shorting cost and availability are ignored. Stocks in the news are often hard to borrow, so
  the short side of A is an upper bound.

## Known weakness of the test, stated now

A's stop is about 0.3% to 0.5% of the price, narrower than many one-minute bars in these
stocks. Bars cannot say whether the stop was touched before or after the high. Rule used: in
the entry bar the stop counts only if the bar closes beyond it; in later bars it counts when
the low (or high, for shorts) reaches it, filled at the stop or at the bar's open if that is
worse. This is the usual convention and it flatters tight stops. Any variant that passes needs
a check against real trades before anything else.

## What would count as support, and as failure (development, 2003-09-10 to 2016-12-30)

The owner's target of 1% net a trade was set for the rebound. Momentum with a tight stop earns
a small amount on many trades, so that number does not apply; the bars below replace it for
this family, **subject to the owner's confirmation before any validation run**.

A variant goes forward only with all of:

1. Sharpe of daily profit, at 2× slippage, at least 1.0;
2. net profit at 2× positive in at least 11 of the 14 calendar years;
3. worst drawdown at 2× under $10,000;
4. net profit at 2× of at least $2,000 a year on the $20,000 account (10%);
5. for A: Sharpe still at least 0.5 at 4× slippage.

If several pass, the highest Sharpe at 2× goes forward. If none passes, the family is parked.

After a pass: the rule is built into the engine (A needs stop entries, and shorts for A1), one
validation run with bars set before it, a fill check against real trades, and only then the
holdout, which is still clean for this family.

## Risks to the hypothesis

Published by authors with something to sell; in-sample selection in the papers (the 5-minute
range and the 10% stop were the best of several); stop fills on bars; crowding since
publication; hard-to-borrow shorts; for B, costs on dozens of trades a day.

## Prior looks at this data

Astra tested three momentum ideas on these development years and parked all three: a volume
surge (−1.65% a trade at 2×), an opening gap continuation (−0.13%) and filing-session momentum
(−0.37%). None used an opening range with a tight stop, or VWAP on an index ETF. Their gross
returns to the close were +0.4% or less, which is a warning for A.

## Addendum, 2026-11-16 00:35 ET: moving averages (owner's request, before any measurement)

The owner asked for the common moving averages to be tried as well: EMA 9, 20, 50 and SMA 8,
20, 50, "all of them". They are added as a fourth set, D, on the same data and costs.

**D on the ETFs (QQQ and SPY), one $20,000 position, flat at the close.** Averages are computed
on regular-session bars and carry over from the previous day, as on a trader's chart.

| | Rule | Variants |
|---|---|---|
| Price against one average | long while the close is above the average, short while below | EMA 9, 20, 50; SMA 8, 20, 50 |
| Crossover of two averages | long while the faster is above the slower, short while below | EMA 9/20, 9/50, 20/50; SMA 8/20, 8/50, 20/50 |

Each on one-minute and five-minute bars, on QQQ and SPY, long and short and long only:
12 rules × 2 bar sizes × 2 ETFs × 2 = 96 variants.

**D on stocks in play.** The opening range breakout (A1) with the fixed stop replaced by an
average: out when a one-minute close crosses the one-minute EMA 9, EMA 20 or SMA 20, or the
five-minute EMA 9 or EMA 20. Five variants.

**Trials.** 101 more, 111 in the family.

**Why the bar is higher for D.** Trying 100 rules guarantees that some look good by luck. Over
13 years the standard error of a Sharpe ratio is about 0.27, and the best of 100 unrelated
rules with no edge at all would be expected to show about 0.8. So for D:

1. Sharpe of daily profit at 2× slippage of at least 1.5 (not 1.0);
2. its neighbours must agree: the same rule with the next shorter and next longer average, and
   on the other bar size, all profitable at 2×;
3. bars 2, 3 and 4 of the main list (11 of 14 years, drawdown under $10,000, $2,000 a year).

A D rule that clears its own bar but whose neighbours lose is treated as luck and does not go
forward.

## Addendum, 2026-11-16 01:10 ET: measuring the real fills of the opening range breakout

The development study is in REPORT.md. The breakout on stocks in play has a real return before
slippage and none after 10 basis points a side; it breaks even at 6 to 9. The 5 basis points
assumed here was a guess. Before anything else is built, the real figure is measured, which is
the lesson of the rebound.

**Sample.** 45 breakout trades a year drawn at random from the 5-minute candidates of 2003 to
2016 (about 620). For each, quotes and trades from the start of the entry bar for 20 minutes.
The owner downloads them; development years only.

**Measured.**

- Entry: the stop order triggers on the first real trade through the opening range. The fill
  is the ask at that moment (and one second later). Slippage is the fill against the range.
- A market exit: the half-spread through the window.
- The fixed stop: the bid when the first trade reaches the stop, against the stop.
- How often the stop was really hit inside the entry bar, which bars cannot see.

**Reading the result, set now.** Cost a side = the mean of entry slippage and exit half-spread.

- 5 basis points or less: build the rule into the engine and take it to validation, once the
  owner has confirmed the bars for this family.
- 8 or more: parked.
- In between: marginal; the owner decides.

## Addendum, 2026-11-16 01:40 ET: which stocks, and four positions at a time (owner's question)

The owner's idea: the choice of stock may matter, and the book could be limited to four
positions. If the return per trade is concentrated in the most active names, taking only
those would lift it clear of the slippage that sinks the 20-name version.

Cuts declared before looking, on the development trades already simulated (no new data):

1. By the paper's own ordering, relative volume rank: 1 to 4, 5 to 10, 11 to 20.
2. The four highest ranks as a strategy: $5,000 a position (no leverage) and $20,000 (four
   times the account), fixed stop and VWAP exit, both sides and long only.
3. By the level of relative volume: at least 3, 5 and 10 times normal.

About 12 more measurements, counted against the family. The reading is the return per trade
before slippage and the slippage at which each breaks even, beside the 20-name figures (0.17%
a trade, break-even 7 to 9 bp). Picking individual tickers by their past results is not
tested: that is fitting to history unless done walk-forward.

**Added 01:50 ET, before looking: one more cut, by share price.** Slippage is mostly a fixed
number of cents, so it is a smaller share of an expensive stock: 2 cents is 10 bp at $20 and
2 bp at $100. If the return per trade (in percent) is similar across prices, expensive stocks
are where the rule survives. Buckets: under $20, $20 to $50, $50 to $100, over $100. Read as
the break-even in cents a share.

## Addendum, 2026-11-16 02:00 ET: three selectors (owner's request), declared before looking

Same development breakout trades (5-minute range, 52,386). Each selector uses only what is
known at 09:35.

1. **News.** (a) An 8-K dated since the prior session's date and before today. (b) The same,
   limited to earnings 8-Ks (item code 22). A filing dated today is not used: the data has no
   time of day, so a release before the open cannot be told from one after the close.
2. **Gap.** The open against the prior close: with the breakout by 1% or more, against it by
   1% or more, or flat; and with it by 3% or more.
3. **Range.** The height of the opening 5-minute range as a share of the 14-day mean true
   range: lowest third, middle third, highest third.

**Reading, set now.** A selector is worth building on only if the chosen group earns at least
twice the unchosen group before slippage, in both halves of development (2003 to 2009 and
2010 to 2016). Anything less is reported as no use. Results are given for the VWAP exit and
the fixed stop, with the break-even in cents a share. About 20 more measurements.

**Added 2026-11-16 02:20 ET, before reading any tick:** the fill measurement is also read for
the trades with a gap of 3% or more in the breakout's direction, the best selector found since
the sample was drawn. Costs are reported in cents a share as well as basis points, against the
break-evens already measured: 2.3 cents for all trades with the VWAP exit, 3.5 cents for the
gap-selected trades, 1.8 cents with the fixed stop. The main entry figure is the quote one
second after the trigger, since an order cannot arrive at the same instant.

## Addendum, 2026-12-12: the validation run, 2017-01-03 to 2023-11-08 (written before reading any of it)

The owner asked for the one validation look at the gap-filtered breakout, using the plan in the
note "Intraday strategies worth backtesting". Nothing from these years has been read for this
family. The holdout stays sealed; only the owner can open it, once, for a frozen rule.

**The rule, frozen.** Exactly the development code (`momentum_study.py`, A4) with the gap
selector, plus the four changes the plan names, and nothing else:

- Universe, in-play test and ranking as in development: first regular-session price over $5,
  mean volume of the prior 14 sessions at least 1,000,000 shares, mean true range over $0.50, no
  split in those sessions; first-5-minute volume at least its 14-session mean; the 20 highest
  ratios each day. Direction from the first 5 minutes (close above open: long; below: short).
- **Gap filter:** the first regular-session price against the prior close is 3% or more in the
  breakout's direction. Ranked first, then filtered, as in development.
- **Entry:** a stop at the 5-minute high (long) or low (short), live from 09:35, filled at the
  level or the bar's open if that is worse.
- **Exit:** the first one-minute close back across the session VWAP (from the entry bar on),
  out at the next minute's open; otherwise the 15:59 close.
- **Change 1, Rule 201 on the short side.** The short-sale restriction is in force if the prior
  session's low was 10% or more under the close before it, or if any trade from 04:00 through
  the trigger minute was 10% or more under the prior close. Then the short is a resting sell
  limit at the opening-range low placed at the trigger, filled at that price only when a later
  minute trades at least one cent above it, and otherwise not at all. That fill pays no entry
  slippage (it is passive) and no exchange fee.
- **Change 2, at most 4 open positions**, $4,000 each (shares rounded down), on a $20,000
  account. Entries are taken in time order; at the same minute, higher relative volume first. A
  position leaving at the open of a minute frees its place for entries in that minute.
- **Change 3, full IBKR Tiered costs** from `costs/calibrations/ibkr_pro_tiered.yaml`:
  commission $0.0035 a share ($0.35 minimum, 1% cap), clearing, pass-through and CAT fees, a
  $0.003 a share remove-liquidity fee on every marketable order, SEC fee and FINRA TAF on every
  sell (long exits and short entries). Intraday shorts pay no borrow fee; availability is not
  modelled (not on disk).
- **Change 4, measured slippage** from the 605 development trades with ticks, by price bucket
  ($5–20 / $20–50 / $50–100 / over $100), in basis points of the price:
  entry one second after the trigger 13.7 / 9.9 / 7.8 / 13.6; entry at the trigger 7.1 / 4.4 /
  4.4 / 3.9; exit half-spread 8.5 / 4.6 / 4.0 / 5.2. At 2× every slippage figure is doubled
  (fees are not).

**The verdict is read from one line, set now:** entry one second after the trigger, 1×
measured slippage, all fees, both sides, the 4-position cap. It passes only with all four of
the plan's bars:

1. Sharpe of daily profit (every session counted, zeros included, ×√252) at least 1.0;
2. net profit positive in at least 5 of the 7 calendar years (2023 runs to 8 November);
3. worst drawdown under $10,000;
4. at least $2,000 a year.

Reported beside it, not chosen among: the same at 2× slippage (a pass that fails there is
**fragile**), entry at the trigger, long and short sides separately, how many shorts Rule 201
touched and how many of those filled, and the year-by-year table. A pass goes to the owner with
two steps before any holdout: the fill sample (about 400 validation trades, gap-filtered shorts
over-sampled; 5 basis points a side or less goes ahead, 8 or more parks it, as set on
2026-11-16), which needs the owner's tick download, and the owner's decision on the holdout. A
failure parks the breakout for good; it is not re-cut on these years.

**Trials.** One validation look of a frozen rule. The breakdowns above are counted as 8 more
measurements: 178 in the family.
