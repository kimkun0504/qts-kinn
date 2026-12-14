# Premarket fade: the dip does not pay; one hold-to-the-close cell is a lead

**Verdict on the holdout (2026-12-14): the lead failed; closed.** $50M to $300M, up 50% or
more at 09:28, short to the close: +2.03% a trade on 207 trades, weekly t 1.09 against 2.5,
the first holdout year −2.98%, the worst trade −362%. The bar was frozen in
[HOLDOUT.md](HOLDOUT.md) before the holdout was read.

## The holdout (2026-12-14, run by the owner)

Run `20261214T145339Z_human_premarket_fade_85ffdb50`, config `holdout`, 2023-11-09 to
2026-11-06, unsealed, code at 5ac4892. The rehearsal on 2018 to 2022 with the same code
reproduced the research within the plan's tolerance (384 trades, +6.25%, t 3.91, against 382,
+6.27%, t 3.92).

| | Holdout | Bar |
|---|---|---|
| Trades | 207 | 50 or more |
| After costs, a trade | +2.03% (median +5.97%) | +0.5% |
| Weekly t | **1.09** | 2.5 |
| Years positive | 2 of 3 (−2.98%, +1.65%, +8.98%) | 2 of 3 |
| At 2x the allowance | +1.83% | (reported) |
| Worst trade | **−361.8%** | |

- Most trades win (the median is +6%), and the few that keep running lose several positions
  each. That is what the report found before, and the reason the mean is too uneven to pass.
- Borrow, still unknown for any year, would only take from it. Closed; the paper ledger may
  keep recording it as a record only.

## The research, to 30 November

**Verdict: closed. Selling short at 09:28 a stock that is up 20% or more before the open, and
buying it back on a dip, does not meet the bar in any group. It loses after costs in most of
them; where it is positive (companies of $50M to $300M up 50% or more, +0.7% to +1.8% a
trade) it is not steady enough. Most trades win a little and a few lose several times the
position. One cell of 36 met the search bar, a different trade from the owner's: a company of
$50M to $300M up 50% or more, held short to the close. It failed its test on 2005 to 2009, so
it is a lead and not a result.**

**Bought back within ten minutes (the owner's correction, read the same evening): all 42
cells lose in the search years, 31 of them in all eight years. Nothing went to a test.** The
stock does dip on most mornings, but the mornings it does not cost more than the dips pay.

81 trials in all. The holdout is untouched.

Plan, universe, fills and costs: [HYPOTHESIS.md](HYPOTHESIS.md). Code:
`research/claude/premarket_fade.py`. Full sessions only, 2005-01-03 to 2023-10-13: 10,122
shorts. The seller receives the low of the 09:28 minute. Borrow is not charged and not checked.

## The search, 2010 to 2017

Mean a trade to the short seller after costs, with the share of winning trades.

| Move before the open | Company | Trades | Bought back at 10:00 | At the close | Dip of 5% | Dip of 10% | Dip 5%, stop 10% | Dip 10%, stop 20% |
|---|---|---|---|---|---|---|---|---|
| 20% to 50% | under $50M | 580 | −4.16% | +0.02% | −2.12% (82% win) | −1.51% (73%) | −2.71% | −1.45% |
| | $50M to $300M | 760 | −1.45% | +0.69% | −0.35% (66%) | +0.08% (59%) | −1.21% | −0.27% |
| | $300M and over | 898 | −0.66% | −0.41% | −0.55% (52%) | −0.39% (47%) | −0.56% | −0.35% |
| 50% or more | under $50M | 210 | −3.87% | +2.69% | −0.11% (81%) | +1.12% (76%) | −4.87% | −2.50% |
| | $50M to $300M | 194 | +0.45% | **+2.99%** | +0.65% (62%) | +1.76% (56%) | −0.56% | +0.74% |
| | $300M and over | 133 | +0.28% | −1.01% | −0.55% (50%) | −0.82% (44%) | −0.32% | −0.51% |

The bar was 150 trades, 1% a trade, a weekly t of 3 and six years of eight positive. Only the
bold cell met it (t 3.07, seven of eight years). The dip of 10% in the same group came
closest among the dip exits (+1.76%, t 2.32, six of eight).

## Why the dip loses

- **The order fills most of the time and the rest is the problem.** In companies under $50M
  up 20% to 50%, a buy order 5% under the short price filled on 78% of trades for +4.7% each.
  The other 22% were bought back at the close at an average loss of 27%. Break-even needed
  that loss to be under 17%.
- **A stop does not rescue it.** With a stop 10% above the short price, 39% of those trades
  were stopped at an average loss of 14% (a stop fills at the worst price of a fast minute,
  or at the reopening after a halt). Every stop cell is negative except one.
- **The first half hour does not help.** Bought back at 10:00, the short lost in four groups
  of six, and in every year for companies under $300M up 20% to 50%. At the prices a short
  would get, these stocks cost more to buy back at 10:00 than they were sold for at 09:28;
  what fade there is comes later in the day.
- **The losses are real, not bad data.** The 20 worst trades are stocks that kept running: GDC
  on 2023-05-01 (shorted at $3.90, closed at $31.00), KOSS on 2021-01-27 ($17.70 to $58.00),
  DWAC on 2021-10-21 ($12.72 to $45.50). Their short prices sit within a few percent of the
  last trade before 09:28.
- **The fill rule is strict but does not decide it.** The low of the entry minute is 0.5%
  (large companies) to 1.5% (the smallest) under that minute's last trade. Adding that back
  to the averages (arithmetic, not a run) leaves every dip cell for moves of 20% to 50%
  negative, which is four trades in five. It would lift the smallest companies up 50% or
  more to about +1.4% and +2.6%, on 210 trades in the stocks least likely to be borrowable.
- **Large companies do not fade at all.** For a company of $300M or more up 20% to 50%
  before the open the short loses 0.3% to 0.7% whichever way it is closed.

## The one cell that met the bar: $50M to $300M, up 50% or more, held to the close

| Period | Trades | A trade after costs | Weekly t | Years positive | Worst trade | Verdict |
|---|---|---|---|---|---|---|
| 2010 to 2017 (search) | 194 | +2.99% | 3.07 | 7 of 8 | −92% | met the bar |
| 2005 to 2009 (test) | 106 | +2.59% | 1.77 | 4 of 5 | −87% | **fails** (t under 2.5) |
| 2018 to 2022 (test, partly seen before) | 382 | +6.27% | 3.92 | 5 of 5 | −304% | passes |
| 2023 to 13 October (read as a lead, see the addendum) | 49 | +4.96% | 1.17 | 1 of 1 | −58% | too few to judge |

By year in the tests: 2005 +4.4%, 2006 +2.9%, 2007 −1.4%, 2008 +5.5%, 2009 +3.8%; 2018 +6.4%,
2019 +12.1%, 2020 +3.5%, 2021 +9.8%, 2022 +0.5%.

- **For it:** positive in 17 of 19 years; the same direction as the fade `recent_search` saw
  from the buyer's side in 2018 to 2022; the entry minute trades a median of $80,000 to
  $300,000 by period, enough for a small order.
- **Against it:** it failed the test set before it was read. The median trade is near zero in
  the search years (+0.06%); the gain is in the tail, and without the best 5% of trades the
  mean falls to 1.4%. The worst trade lost three times the position, and the five worst of
  2018 to 2022 lost more than ten positions between them. 2022 made 0.5%. It is one cell of
  36, and it is not the trade that was asked for.
- **Borrow decides whether it exists.** A company of $50M to $300M that is up 50% before the
  open is among the hardest stocks to borrow. There is no stock-loan data on disk for any
  year. If the shares cannot be had at 09:28 on most of these mornings, there is no trade.

## Bought back within ten minutes (addendum of 17:32 ET, 42 cells)

The owner's correction: the trade is meant to be over by about 09:38, buying the dip that
profit-taking makes at the open. Same signals and the same short at the low of the 09:28
minute. Seven ways out: the opening auction; 09:31, 09:35 or 09:38 at the high of that
minute; a resting buy order 3%, 5% or 10% under the short price, bought back at 09:38 if it
has not filled. Search years 2010 to 2017, mean a trade after costs.

| Move before the open | Company | Trades | Open | 09:31 | 09:35 | 09:38 | Dip 3% | Dip 5% | Dip 10% |
|---|---|---|---|---|---|---|---|---|---|
| 20% to 50% | under $50M | 580 | −1.18% | −5.16% | −5.24% | −5.07% | −2.78% | −3.31% | −4.36% |
| | $50M to $300M | 760 | −0.79% | −2.61% | −2.69% | −2.34% | −1.31% | −1.63% | −2.13% |
| | $300M and over | 898 | −0.50% | −1.38% | −1.07% | −0.90% | −0.66% | −0.83% | −0.84% |
| 50% or more | under $50M | 210 | −1.66% | −7.71% | −5.87% | −5.74% | −3.88% | −3.91% | −3.98% |
| | $50M to $300M | 194 | −1.28% | −2.90% | −1.64% | −1.13% | −1.13% | −0.81% | −0.76% |
| | $300M and over | 133 | −0.60% | −1.70% | −0.64% | −0.37% | −0.35% | −0.18% | −0.31% |

No cell meets the bar; every one is negative, and 31 of the 42 are negative in all eight
years. The test years were not read for these cells.

**The dip is there on most mornings.** Between the short and 09:38 the lowest trade is a
median 5.0% under the short price in companies under $50M up 20% to 50%, and 2.9% under in
$50M to $300M. A 3% order fills on 67% and 49% of those mornings.

**The other mornings cost more.** In the smallest companies the 3% order made 2.7% on the two
mornings in three it filled and lost 13.7% on the third, bought back at 09:38. In $50M to
$300M it made 2.8% on half and lost 5.2% on the other half.

**Without the worst-price rule and before any cost** (the last trade of the 09:28 minute
against the last trade of each later minute), the short's gain:

| Move | Company | To the opening price | To 09:31 | To 09:35 | To 09:38 |
|---|---|---|---|---|---|
| 20% to 50% | under $50M | +0.54% | −0.43% | −1.49% | −1.75% |
| | $50M to $300M | +0.30% | +0.11% | −0.40% | −0.31% |
| | $300M and over | +0.13% | +0.01% | +0.09% | +0.18% |
| 50% or more | under $50M | +0.31% | −1.66% | −1.65% | −1.71% |
| | $50M to $300M | +0.22% | +0.31% | +0.85% | +1.15% |
| | $300M and over | +0.18% | +0.34% | +0.76% | +0.87% |

- **The fall into the open is 0.1% to 0.5%.** That is under the commission and the auction
  allowance, which is why buying back at the open loses 0.5% to 1.7% once the short is filled
  at the low of its minute.
- **The smallest companies rise after the open.** By 09:35 they are 1.5% above the 09:28
  price on average, before any cost.
- **Companies of $50M or more up 50% do drift down, about 1% by 09:38.** Getting in and out
  costs more than that: the low of the entry minute is 0.6% to 1.2% under its last trade,
  and the high of the 09:35 minute is 0.8% to 1.4% over its last trade.
- So the worst-price rule is what turns the small drift in the larger companies into a loss,
  and it is not what sinks the smallest ones. Real quotes at 09:28 and 09:35 would say how
  much of that rule a careful limit order avoids; there are none on disk for these minutes.

The mid-price table goes beyond the description named in the addendum (it named only the
09:35 high against its last trade). It chooses no cell.

## What this says

- The owner's rule, short at 09:28 and buy the dip, wins often and loses on average, whether
  the dip is waited for all day or for ten minutes. The stocks that do not dip are the ones
  that keep running, and in ten minutes they run further than the dips pay.
- The fade after a large premarket rise is real in small companies and is collected by
  holding to the close, without a target. That agrees with `recent_search` and adds 13
  earlier years. It has not passed a test here.
- The next step for the lead is not more history. It is a few weeks of mornings recording
  whether IBKR has the shares to lend at 09:28 on each signal, as the after-hours short's
  ledger asks.

Not tested: an entry after the open (for example after the first half hour), a trailing
buy-back, fills against real quotes, news against no news, short interest, the closing price against a 15:30 exit.

## Reproduce

```
cd research/claude
uv run python premarket_fade.py scan --budget 150 --workers 3
uv run python premarket_fade.py collect 2005 2023
uv run python premarket_fade.py search
uv run python premarket_fade.py test up50 small close
uv run python premarket_fade.py check up50 small close
uv run python premarket_fade_quick.py collect 2005 2023
uv run python premarket_fade_quick.py search
uv run python premarket_fade_quick.py describe
```
