# Premarket fade: the forward test of the one lead (paper)

Written 2026-12-14, before any session after the research has been read for this rule. One
of the three leads the owner chose to forward-test. [REPORT.md](REPORT.md) says what this
test is for: "The next step for the lead is not more history."

## The rule, unchanged from the research

The one cell that met the search bar: **a company of $50M to $300M, up 50% or more before
the open, sold short at 09:28 and bought back at the official close.**

- A listed common stock (vendor type CS or ADRC) with a market value of $50M to $300M on the
  session before, and a previous close of $1 or more.
- Before 09:28 (bars from 04:00 to 09:27) it traded $50,000 or more, and the close of its last
  bar is 50% or more over the previous close and $1 or more.
- Sold short at the **low** of the first bar from 09:28 to 09:29; no bar there, no trade.
- Bought back at the official close. Costs as the research: commission both ways and the
  auction allowance on the close (`2 × commission + tier(adv)`); no borrow fee was charged
  in the research, and the ledger records it apart.

Beside it, not the rule: the highest price after the entry (how far against the short it
went before the close). The research's worst trade lost three times the position.

## What the ledger records that the history could not

1. **Borrow.** Whether IBKR had shares to lend at 09:28, and at what fee, recorded by the
   owner on the morning (`--borrow SYMBOL="yes, 35%"` or `"no"`). There is no stock-loan data
   on disk for any year, and the report names borrow as what decides whether the trade
   exists.
2. **The short-sale circuit breaker.** Whether Rule 201 was already in force at 09:28 (it
   is in force for a stock that fell 10% the session before), recorded with the borrow.

## Bars, set now

Read when 50 signals have settled, or on 2027-06-30, whichever comes first.

| Result | Then |
|---|---|
| Borrow recorded on at least 30 signals, available on 60% or more of them, **and** mean after costs and the recorded borrow fee ≥ +1.0% a trade on the borrowable ones | Write a small live plan (owner's decision) |
| Borrow available on under 40% of recorded signals, **or** mean after costs ≤ 0 | Retire |
| Anything else | Keep the ledger running for another 50 signals, then decide with no further extension |

A signal with no borrow record counts in the mean but not in the borrow share. No parameter
is changed during the forward test. Signals are never removed after the fact.

## Not the holdout

The ledger reads sessions from 2026-12-14 on, never earlier ones.
