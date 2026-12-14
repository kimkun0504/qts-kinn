# MACD on one-minute bars: no edge before costs, and costs every time

**Verdict: closed. Buying a liquid stock a minute or two before its one-minute MACD crosses
its signal line, and selling just before it crosses back, makes nothing before costs (−0.002%
to −0.004% a trade over 25.4 million round trips) and loses 0.10% to 0.20% a trade after
them, in every year from 2010 to 2017 and in every size of company. Acting early is no
better than acting on the cross itself.** 6 trials. The test years and the holdout were not
read.

Plan, rule and costs: [HYPOTHESIS.md](HYPOTHESIS.md). Run through the Lab's minute rules
(template `macd_cross`); the owner can change every number there and run it again.

## The search, 2010 to 2017

MACD 12, 26, 9 on one-minute closes from 04:00, long only, window 04:00 to 12:00, each order
filled at the first trade of the next minute, $2,000 a position.

| Company | When it acts | Round trips | Before costs | After costs | Costs doubled | Won | A stock a day | Held |
|---|---|---|---|---|---|---|---|---|
| $10B and over | 2 minutes early | 3,273,515 | −0.002% | −0.097% | −0.139% | 27% | 4.4 | 17 min |
| | on the cross | 4,854,771 | −0.003% | −0.098% | −0.140% | 23% | 6.5 | 12 min |
| $2B to $10B | 2 minutes early | 4,580,407 | −0.003% | −0.147% | −0.227% | 25% | 4.1 | 17 min |
| | on the cross | 6,985,809 | −0.003% | −0.148% | −0.228% | 21% | 6.2 | 12 min |
| $300M to $2B | 2 minutes early | 2,237,744 | −0.004% | −0.196% | −0.299% | 27% | 3.9 | 18 min |
| | on the cross | 3,452,917 | −0.004% | −0.197% | −0.301% | 22% | 6.1 | 12 min |

Every cell is negative in all eight years, and the yearly means barely move (large, early:
−0.095% to −0.102%). The bar was a positive mean after costs, a weekly t of 3 and six years
of eight; nothing is near it.

## What the numbers say

- **There is nothing for costs to eat.** Before any cost the average round trip loses two to
  four thousandths of a percent. The weekly t of that figure is −1.6 to −3.5: slightly worse
  than nothing, not better.
- **Costs are 0.09% to 0.19% a round trip** at $2,000 a position: IBKR's $0.35 minimum each
  way is 0.035% of it, the rest is the spread and fees, and the spread is wider the smaller
  the company. A larger position shrinks the commission share but not the spread.
- **Acting early changes the count, not the result.** Two minutes early makes a third fewer
  trades and holds them longer, wins a little more often (27% against 23%), and has the same
  mean. About a quarter of trades end ahead after costs.
- **It trades a great deal.** Four to six round trips a stock a day; in the largest companies
  1,600 round trips a day, which at $2,000 each loses about $3,100 a day.
- **Before 09:30 is worse.** 1% to 5% of the trades start before the open; before costs they
  lose 0.01% to 0.05%, where the indicator moves in steps on few trades.

## What was not tried

Other MACD lengths, a longer lead, a filter on the trend or the time of day, short sales,
five-minute bars. Each is one more trial on a rule with no edge before costs in six cells, so
none was run. The owner can try any of them in the Lab: the lengths and the lead are
parameters, the window and the fill are settings.

## Checks

- The engine against a separate plain loop on four stock-days (AAPL 2010-03-15, MSFT
  2010-05-06, XOM 2010-02-09, GOOGL 2010-06-21): the same 26 round trips, minute for minute
  and price for price.
- The rule passed the Lab's check that its answers do not change when later minutes are cut
  off, on six sessions of each run.

## Reproduce

In the Lab: template `macd_cross`, universe as in the plan, parameter `lead` 2 or 0. From
the terminal: `uv run kinn lab run src/kinn/lab/templates/macd_cross.py --period search`.
