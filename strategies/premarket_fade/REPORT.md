# Premarket fade: the dip does not pay; one hold-to-the-close cell is a lead

**Verdict: closed. Selling short at 09:28 a stock that is up 20% or more before the open, and
buying it back on a dip, does not meet the bar in any group. It loses after costs in most of
them; where it is positive (companies of $50M to $300M up 50% or more, +0.7% to +1.8% a
trade) it is not steady enough. Most trades win a little and a few lose several times the
position. One cell of 36 met the search bar, a different trade from the owner's: a company of
$50M to $300M up 50% or more, held short to the close. It failed its test on 2005 to 2009, so
it is a lead and not a result.** 39 trials.
The holdout is untouched.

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

## What this says

- The owner's rule as stated, short at 09:28 and buy the dip, wins often and on average makes
  nothing or loses. The stocks that do not dip are the ones that double.
- The fade after a large premarket rise is real in small companies and is collected by
  holding to the close, without a target. That agrees with `recent_search` and adds 13
  earlier years. It has not passed a test here.
- The next step for the lead is not more history. It is a few weeks of mornings recording
  whether IBKR has the shares to lend at 09:28 on each signal, as the after-hours short's
  ledger asks.

Not tested: an entry after the open (for example after the first half hour), a trailing
buy-back, news against no news, short interest, the closing price against a 15:30 exit.

## Reproduce

```
cd research/claude
uv run python premarket_fade.py scan --budget 150 --workers 3
uv run python premarket_fade.py collect 2005 2023
uv run python premarket_fade.py search
uv run python premarket_fade.py test up50 small close
uv run python premarket_fade.py check up50 small close
```
