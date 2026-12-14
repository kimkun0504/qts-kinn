# Hypothesis: market close momentum in the index funds

Written 2026-12-12, before any measurement. Pick 3 of the owner's note "Intraday strategies
worth backtesting", tested after the gap-filtered breakout failed validation and the
earnings-gap day trade met no bar (both 2026-12-12).

## Rationale

The return up to the last half hour predicts the last half hour: Gao, Han, Li and Zhou (JFE
2018) in SPY; Baltussen, Da, Lammers and Martens (JFE 2021) across 60 futures, 1974 to 2020,
equity index futures 6.86% a year at a Sharpe of 1.73 before costs, weaker after 2000. The
flows are mechanical: leveraged and inverse funds rebalance near the close in the direction of
the day's move, and dealers short gamma hedge the same way. Costs in these funds are a cent.

## The rule

- **Funds:** SPY, QQQ (traded as QQQQ from 2004-12-01 to 2011-03-22) and IWM. Sessions with no
  15:30 minute (early closes) are skipped.
- **Checked close:** the vendor's daily close when it lies within the range traded from 15:59
  to 16:05; otherwise the 15:59 close. (From 2010 on the daily close lies within the closing
  prints on 94% to 99.7% of days; before 2010 on 40% to 60%, so the check matters.)
- **Signal:** the last regular-session price at or before 15:29 against the prior session's
  checked close. Above it: buy. Below: sell short. Unchanged: nothing.
- **The 1% cell:** only when that return is 1% or more either way.
- **Entry:** the open of the 15:30 minute, one cent worse. **Exit:** the checked close, as a
  market-on-close order, one cent worse.
- **Size:** $20,000 account, one third ($6,667) in each fund, shares rounded down.
- **Costs:** fees from `ibkr_pro_tiered` (commission, clearing, pass-through, CAT; the
  remove-liquidity fee at entry, the auction fee at exit; SEC fee and FINRA TAF on sells).
  Slippage one cent a share each way at 1× (the cent above), two cents at 2×. Intraday shorts
  pay no borrow. Rule 201 is ignored (these funds fell 10% in a day on one or two days).

## Cells, set now (6), and the pooled rule

Three funds × every day and the 1% condition. The **pooled rule** is the three funds together
(their daily profits added). The verdict is read from the pooled rule, at 2× slippage.

## Periods and the reading, set now

- **Search: 2003-09-10 to 2012-12-31.** The rule goes forward only if the pooled every-day rule
  has a net Sharpe (daily profit, every session, ×√252) of 0.8 or more and the pooled 1% cell
  earns 8 basis points or more a trade net, both at 2×.
- **Test, read once, only if it went forward: 2013-01-02 to 2023-11-08.** It passes only if
  the pooled every-day rule has a net Sharpe of 0.8 or more, the pooled 1% cell 8 basis points
  a trade or more, both at 2×, and the pooled every-day rule's net profit at 2× from
  2018-01-02 to 2023-11-08 is positive.
- Reported beside it, not chosen among: 1× slippage; each fund's cells; a diagnostic exit at
  the 15:59 close; year-by-year profit.
- **If it passes:** once, the same rule in the 2× leveraged funds SSO and QLD (from 2006-06-21)
  as a sizing choice, not a new rule; then the owner's decision on paper trading and the
  holdout, which stays sealed.

## Risks

Small dollars at 1× (about 6% a year is about $1,200). Gamma is not on disk; the 1% cell stands
in for it. The close may have changed since 2022 with zero-day options, and the noise-area test
on SPY came out small (Sharpe 0.54 at a cent a share on 2003 to 2016).

## Trials

6 cells, 2 pooled readings and 2 diagnostic exits: 10, and 2 prior: 12 in the family.

## Addendum, 2026-12-12: one reading of the 1% cell on 2013 to 2023 (written before reading it)

The search bars were not met (REPORT.md), so by the plan above the test years would stay
unread. This addendum departs from that, once, for a stated reason, and the departure is part
of the record.

**Why.** Gross, the pooled 1% cell earned +11.3 basis points a trade on 2003 to 2012 (t about
8.7); it failed on costs. The slippage (a cent a share each way) and most of IBKR's fees are
fixed in cents a share, and the funds' prices roughly tripled after 2012 (QQQ's median was $43
in the search years), so the same cents cost about a third as much in basis points. Whether the
gross effect lasted after 2012 is the open question, and those years are unread.

**The reading, once:** the pooled 1% cell alone, exactly as defined above, 2013-01-02 to
2023-11-08. It passes only with all of, at 2× slippage:

1. mean net of 8 basis points a trade or more;
2. net Sharpe of its daily profit (every session, zeros included) of 0.8 or more;
3. net profit positive in 2013 to 2017 and in 2018-01-02 to 2023-11-08.

The every-day rule is no longer part of the verdict (it lost before costs were large enough to
matter); its test-year figures are printed as diagnostics. Also printed, not chosen among: 1×,
each fund, by year. A pass goes to the owner for paper trading and the holdout, with the one
sizing check in SSO and QLD from the plan. A failure closes the family; no other cut is read.

**Trials.** 1 reading and 4 diagnostics: 17 in the family.
