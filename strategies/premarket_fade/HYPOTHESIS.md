# Premarket fade: selling short a stock that is up 20% before the open

Written 2026-11-30 17:06 ET, before anything in this family is measured. The owner's idea
today: "if a stock is up 20+ percent during premarket, then shorting the stock right before
open around 9:28 and buying at dip."

## Why

A stock up 20% or more before the open has been bought by people chasing news in thin
trading. At 09:30 the regular session brings sellers: holders taking the gain, the company
itself selling shares into the rise, and traders who bought earlier. If the premarket price
is too high, the first minutes of the session are where it comes back.

## What is already known

- `recent_search` (family 9, 2018 to 2022, 716 cells, buyer's side): stocks up 20% to 50%
  before the open lost about 4% from 08:00 or 09:00 to the close; stocks up 50% or more
  lost 6% to 7% (t about −7, every year). The fade shrank each year: about 8% in 2018, 1%
  or less in 2022. Measured before a short's costs and in stocks with $250,000 a day.
- `short_search` and `runner_close` left shorts inside the day untested.
- Not measured anywhere: an entry at 09:28, a buy-back on a dip, the years before 2018, and
  companies with little normal trading.

So 2018 to 2022 is not a clean test for this idea. 2010 to 2017, 2005 to 2009 and 2023
have never been read before the open.

## Universe and signal

Common stock, any exchange in the panel, previous close $1 or more, market value known.
On session D, from the minute bars before 09:28 (which start at 04:00):

- the last trade before 09:28 is **20% or more above the previous close** (the previous
  close put in today's share units), and is $1 or more;
- **$50,000 or more** has traded before 09:28.

**Sell short at 09:28:** the seller receives the **low of the 09:28 minute** (the worst
price of the minute). If nothing trades in that minute, the low of 09:29. If neither
trades, no trade.

Two sizes of move: **20% to under 50%**; **50% or more**.
Three sizes of company (market value the day before): **under $50M**; **$50M to $300M**;
**$300M and over**.

## Buying back: six ways to read "buying at dip"

The owner did not say what the dip is. Six fixed readings, chosen now:

1. `ten`: buy back at **10:00** (the high of the first minute traded at or after 10:00).
2. `close`: buy back at the **closing auction**.
3. `dip5`: a resting buy order **5% under the short price**, from the minute after the
   entry; if it never fills, the closing auction.
4. `dip10`: the same at **10% under**.
5. `dip5_stop10`: `dip5`, with a stop that buys back if the price goes **10% above** the
   short price.
6. `dip10_stop20`: `dip10`, with a stop **20% above**.

**Fills.** A resting buy order fills at its price only when a later minute trades under
it. A stop fills at the high of the minute that reaches it (the worst price of the minute,
which after a trading halt is the reopening price or worse). If a minute reaches both, the
stop is taken. A stock with no trade at the close is bought back at its last trade.

2 moves × 3 sizes × 6 exits = **36 cells**. Family `premarket_fade`.

## Costs

Commission both ways ($0.0035 a share, at least 0.0175% and at most 1% of the trade). The
entry, the 10:00 exit and the stop already take the worst price of their minute. The
closing auction pays the auction allowance (0.25% under $1M a day, 0.10% under $10M, 0.05%
under $100M, 0.02% above). A filled resting order pays commission only.

**Borrow is not charged and not checked.** A short closed the same day pays no overnight
fee, but the shares have to be available to borrow at 09:28, and these are the stocks where
they most often are not. There is no stock-loan data on disk. A cell that passes is a
finding to check against the broker's list, not a trade.

## Periods and what counts

- **Search: 2010 to 2017.** A cell goes forward only with 150 trades or more, a mean of 1%
  or more a trade after costs, a weekly t of 3 or more, and six years of eight positive.
- **Test: 2005 to 2009 and 2018 to 2022,** each cell that goes forward run once. Pass: 0.5%
  or more, weekly t of 2.5, four years of five positive, in both. Trading before the open
  is thin in the early years; a cell with fewer than 50 trades in 2005 to 2009 is reported
  as too thin to judge there, and then rests on 2018 to 2022 (partly seen, above) and 2023.
- **Check: 2023 to 13 October,** once, for a cell that passes.
- **Holdout: from 2023-11-09, sealed.** Not read.

For every cell the report gives the worst trade and the worst 1% of trades beside the mean:
a short can lose more than its size.

36 trials in the search; each test run is one more.

## Risks to the reading

- **Borrow**, above. The largest fades are likely in the smallest companies.
- **The entry price.** A short sale before the open has to be a limit order; the low of the
  minute is the least favourable trade of that minute but the minute may have traded few
  shares. The report gives the dollars traded in the entry minute.
- **The short-sale rule.** If the stock fell 10% the day before, a short cannot be sold at
  the bid on D. Not modelled.
- **Halts.** These stocks are halted often. A stop cannot fill during a halt; the fill
  above uses the reopening minute, which the bars record.
- **Bad prints.** Premarket bars can carry a wrong price. The $50,000 traded and the
  worst-price fills limit what one print can do; the top winners are checked by hand if a
  cell passes.
- **Survivorship.** The panel keeps delisted stocks.

## Looked at before writing this

Only the layout of the data: the columns of the panel and the minute bars, and how many
symbols have bars before 09:30 on five sample days (1,335 on 2005-03-16, where the bars
start at 08:00; 965 on 2008-03-12; 1,264 on 2012-03-14; 1,013 on 2016-03-16; 3,625 on
2021-03-17). No prices or returns.

**Results, 2026-11-30 17:14 ET.** In REPORT.md. Search: one cell of 36 meets the bar, `up50
small close` (a company of $50M to $300M up 50% or more, held to the close): +2.99% a trade,
weekly t 3.07, seven years of eight, 194 trades. None of the dip exits meets it. Test of that
cell, run once: 2005 to 2009 +2.59%, weekly t 1.77, four years of five, 106 trades (fails the
t of 2.5); 2018 to 2022 +6.27%, t 3.92, five of five (passes). It had to pass both: **it
fails.** 38 trials.

## Addendum, 2026-11-30 17:15 ET: two things read after the result

Written before either is read.

1. **A check of the data and of the fills, not a trial.** (a) The 20 worst trades of all
   years: the short price against the last trade before 09:28 and against the last trade of
   the entry minute, to see whether wrong prints make the losses. (b) What the worst-price
   rule costs at the entry: the low of the entry minute against that minute's last trade, by
   group (the entries are collected again with that one column added). (c) How the dip cells
   split in the search years: the share of resting orders filled, and the mean of the trades
   that were not. No cell is chosen or changed by any of it.
2. **The 2023 check of `up50 small close`, 1 trial.** The plan allowed the check only for a
   cell that passed, and this one failed its early test on the weekly t. It is read anyway,
   as a lead and not as a pass: 2018 to 2022 had been partly seen from the buyer's side, so
   2023 is the only recent period that is new. Whatever it shows, the verdict above stands.

**Results of the addendum, 2026-11-30 17:18 ET.** (1a) The 20 worst trades are stocks that kept
rising (GDC, KOSS, DWAC and others); their short prices are within a few percent of the last
trade before 09:28. No wrong prints. (1b) The low of the entry minute is 0.5% to 1.5% under
the minute's last trade, by group. (1c) In REPORT.md: the 5% orders fill on a third to
four-fifths of trades and the 10% orders on an eighth to two-thirds; the unfilled trades lose
2% to 27% on average. Reading (1) also
printed, for `up50 small close`, the mean without the best 5% of trades (1.4% in the search
years) and the sum of the five worst trades; not in the addendum, the same cell, no new
trial. (2) 2023: +4.96% on 49 trades, weekly t 1.17. 39 trials in all.

## Addendum, 2026-11-30 17:32 ET: bought back within ten minutes (the owner's correction)

Written before anything below is measured. The owner, on reading the result: "you need to
short and buyback within 10 mins so for example buy at 928 and at 930 people profit take
which causes the dip which is when you buy back." The six exits above did not test that: the
shortest was 10:00 and the resting orders stayed open all day.

**Same signals, same short at the low of the 09:28 minute, same two moves and three sizes.**
Seven ways to buy back, all by 09:38:

1. `open`: at the **opening auction** (the official opening price).
2. `m931`: at **09:31** (the high of the first minute traded at or after 09:31).
3. `m935`: at **09:35**, the same way.
4. `m938`: at **09:38**, the same way.
5. `dip3`: a resting buy order **3% under the short price** from the minute after the entry;
   if it has not filled by 09:38, bought back at 09:38 as in 4.
6. `dip5`: the same at **5% under**.
7. `dip10`: the same at **10% under**.

A stock that has not opened by the time named (a delayed open or a halt) is bought back at
the high of its first minute traded after it. Fills and costs as above: a resting order fills
at its price only when a later minute trades under it; the opening auction pays the auction
allowance; timed buy-backs pay the high of their minute; commission both ways; borrow not
charged and not checked.

2 moves × 3 sizes × 7 exits = **42 cells**, family `premarket_fade`. The same bars: search
2010 to 2017 (150 trades, 1% a trade after costs, weekly t of 3, six years of eight); test
2005 to 2009 and 2018 to 2022, each cell that goes forward run once (0.5%, t 2.5, four years
of five, in both; fewer than 50 trades in 2005 to 2009 is too thin to judge); 2023 once for
a cell that passes.

Also recorded, as description and not as cells: the lowest price reached between the entry
and 09:38 against the short price (how deep the dip is, which no order can be sure of
getting), and the high of the 09:35 minute against that minute's last trade (what the
worst-price rule costs at the buy-back).

**Known before reading:** from the 39 trials above I know how these groups did to 10:00 and
to the close in the search years, and that companies of $50M to $300M up 50% or more fade
over the day in every period. Nothing between 09:28 and 09:38 has been read in any period.

**Results, 2026-11-30 17:35 ET.** In REPORT.md. No cell of the 42 meets the bar: every one is
negative in the search years (−0.18% to −7.71% a trade) and 31 are negative in all eight
years. No test was run. 81 trials in all. The description went further than named above: the
last trade of the 09:28 minute against the opening price and the last trades of 09:31, 09:35
and 09:38, before costs (a fall of 0.1% to 0.5% into the open; the smallest companies 1.5%
higher by 09:35; companies of $50M or more up 50% about 1% lower by 09:38). No cell was
chosen from it.
