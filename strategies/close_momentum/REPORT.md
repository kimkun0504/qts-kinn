# Market close momentum in the index funds

**Verdict on the plan as written: failed in the search years (2003-09-10 to 2012-12-31), so the
test years were not read under it.** The pooled every-day rule lost money at both slippage
levels (net Sharpe −1.57 at 2×, −0.35 at 1×), and the pooled 1% cell earned 2.5 basis points a
trade at 2× (5.7 at 1×) against a bar of 8. Plan: [HYPOTHESIS.md](HYPOTHESIS.md). Code:
`research/claude/close_momentum.py`. The holdout was not touched.

## Search, 2003-09-10 to 2012-12-31 ($6,667 a fund, every session counted)

| Cell | Slippage | Trades | Net Sharpe | $ a year | Net bp a trade | Years positive | Worst drawdown |
|---|---|---|---|---|---|---|---|
| **Pooled, every day** | 2× | 6,931 | **−1.57** | −1,908 | −3.86 | 1 of 10 | −$18,033 |
| **Pooled, 1% cell** | 2× | 2,284 | 0.39 | 402 | **2.47** | 5 of 10 | −$5,318 |
| Pooled, every day | 1× | 6,931 | −0.35 | −426 | −0.86 | 4 of 10 | −$7,633 |
| Pooled, 1% cell | 1× | 2,284 | 0.91 | 934 | 5.74 | 7 of 10 | −$3,558 |
| SPY / QQQ / IWM, every day | 2× | about 2,310 each | −0.84 / −3.63 / 0.03 | | −2.20 / −9.48 / 0.10 | | |
| SPY / QQQ / IWM, 1% | 2× | 573 / 781 / 930 | 0.63 / −0.74 / 1.01 | | 4.98 / −4.53 / 6.81 | | |

Exit at the 15:59 close instead of the closing auction (diagnostic): −1.61 and 0.46, the same
picture.

- **The effect is real before costs, and costs take it.** Gross, the every-day rule earns
  +4.3 basis points a trade (standard error 0.5) and the 1% cell +11.3 (standard error 1.3,
  t about 8.7): SPY +10.2, QQQ +8.1, IWM +14.6. One cent each way is 3.3 basis points at the
  prices of those years (QQQ's median was $43), and IBKR's fees on a $6,667 order add about
  one more each way.
