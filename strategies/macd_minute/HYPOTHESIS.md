# MACD on one-minute bars: buy just before it crosses up, sell just before it crosses down

Written 2026-12-01 08:40 ET, before anything in this family is measured. The owner's idea
today: "i want to try out a intraday strategy just using MACD, trading window should be 4AM -
12PM, on 1 min candles, 1-2 mins before MACD is about to cross the signal line upwards buy
then right before it is about to cross the signal line downwards sell. you can probably
calculate the slopes to achieve this."

## Why it might work, and why it might not

A MACD cross is a change in short-term momentum, and getting in a minute or two before the
cross gets a better price than the many who act on the cross itself. Against it: MACD on
one-minute bars is a smoothed copy of the last half hour of prices, known to everyone, and a
one-minute trend in a liquid stock is mostly noise around the bid and the ask. A rule that
trades many times a day pays the spread and the commission each time, so it needs an edge of
several hundredths of a percent a trade before it makes anything.

## The rule, fixed now

- **Bars.** One-minute bars from 04:00 New York time. A minute with no trade keeps the last
  close. The indicator starts again each session at 04:00 (nothing carried from the day
  before).
- **MACD.** The standard one: the 12-minute exponential average of the close less the
  26-minute one; the signal line is the 9-minute exponential average of that.
- **About to cross up.** The gap (MACD less signal) is below zero and rising, and at its
  last one-minute slope it reaches zero within **2 minutes**. Buy in the next minute.
- **About to cross down.** The gap is above zero and falling, and at its last slope it
  reaches zero within 2 minutes. Sell in the next minute.
- **Window.** Signals from 04:00; no new purchase from 11:58; everything sold at 12:00. One
  position a stock at a time, long only, as many round trips a day as the rule gives.
- **Orders.** A purchase needs the stock to trade within 2 minutes of the signal, or it is
  dropped. A sale waits for the next trade.

## Universe: three sizes of liquid stock

A one-minute indicator needs a trade in most minutes. Common stock, previous close $5 or
more, by market value and normal dollar volume the day before:

- **large**: $10B and over, $50M a day or more;
- **mid**: $2B to $10B, $20M a day or more;
- **small**: $300M to $2B, $10M a day or more.

## Cells

3 sizes × 2 timings = **6 cells**, family `macd_minute`:

- **early** (the owner's rule): act when the cross is 2 minutes away, as above;
- **cross** (the comparison): act on the minute the gap has changed sign.

## Prices and costs

The main reading fills each order at the **first trade of the next minute** and charges the
cost model's half-spread and IBKR commission each way on a $2,000 position (the spread
doubled for the 2× figure). A cell that looks worth anything is read again at the **worst
price of the next minute** (the high for a purchase, the low for a sale), the rule the other
intraday studies use. No position cap: every signal is a trade.

## Periods and what counts

- **Search: 2010 to 2017.** A cell goes forward only if, after costs at the first-trade fill,
  the mean trade is above zero, the weekly t is 3 or more and six years of eight are
  positive. The mean before any cost is reported beside it, to show whether there is an edge
  for costs to eat.
- **Test: 2005 to 2009 and 2018 to 2022,** each cell that goes forward run once: positive
  after costs, weekly t of 2.5, four years of five, in both.
- **Check: 2023 to 13 October,** once, for a cell that passes.
- **Holdout: from 2023-11-09, sealed.** Not read.

Described and not counted as cells: the trades before 09:30 beside those after it, and the
number of round trips a stock a day.

6 trials in the search; each later run is one more.

## Risks to the reading

- **No quotes.** The first trade of a minute may be at the bid or the ask; the half-spread
  is a model. The worst-price reading bounds it from the other side.
- **Thin minutes before 09:30.** With few trades the indicator moves in steps and orders may
  fill minutes later; the premarket trades are shown apart.
- **The anticipated cross may not come.** A purchase made before a cross that then fails is
  held until the rule next says sell or until 12:00. This is the rule as stated.
- **Scale.** At $2,000 a position IBKR's $0.35 minimum is about 0.02% each way.

## Known before starting

Nothing in this repository has measured an indicator on one-minute bars. The intraday
studies so far (`intraday_momentum`, the rebound, `premarket_fade`) all found that
frequent intraday trades in small stocks lose to costs. No MACD result has been seen.

## How it is run

Through the Lab's new minute rules (`minute_signal(day)`, template `macd_cross`), built for
this study and for the owner to change the numbers himself. The engine is tested on made-up
bars before any real run.

**Results, 2026-12-01 08:56 ET.** In REPORT.md. No cell meets the bar. Before any cost the
mean trade is −0.002% to −0.004% in all six cells (25.4 million round trips); after costs it
is −0.10% (large), −0.15% (mid) and −0.20% (small), negative in every year. No test was run.
6 trials. Before the cells were read, the engine was checked against a separate plain loop on
four stock-days (26 round trips, same minutes and prices), without looking at returns. Afterwards half a year of the large,
early cell (2017-01 to 2017-06) was run again to look at the Lab page; nothing new was read
from it.
