# Closing bids: the forward test (paper)

Written 2026-12-14, before any session after the research has been read for this rule. The
owner chose to forward-test the three surviving leads (closing_bids, premarket_fade,
after_hours long) instead of starting new historical searches. Their history has been read:
the search and both test periods, with only the sealed holdout left. Only new sessions can
add evidence.

## The rule, unchanged from the research

The cell that went to the tests in [REPORT.md](REPORT.md): **$2B and over, close 2% or more
under the 15:49 price, sold at the next open.**

- A listed common stock (vendor type CS or ADRC) with a market value of $2B or more on the
  session before, normal dollar volume of $250,000 or more and a close of $1 or more.
- The 15:49 price is the close of the last minute bar from 15:40 to 15:49. The official
  close is 2% to 30% under it.
- The closing minutes (16:00 to 16:05) traded $50,000 or more, and the official close lies
  inside the prices that printed in them (the research's data check).
- No results 8-K (item 2.02) accepted from 12:00 on the session to 09:30 on the next one.
- Bought at the official close, sold at the next session's open. Costs as the research: the
  auction allowance and commission both ways (`2 × tier(adv) + 2 × commission`).

Beside it, not the rule: the same trade with SPY sold short over the same night (the
research's "hedged" cell, 0.03% for the SPY side).

## What the ledger records that the history could not

1. **Whether it can be traded.** A limit-on-close order must be resting before the
   exchange's cut-off (15:50 NYSE, 15:55 Nasdaq), but a small account cannot leave orders
   in every large stock. For each fill the ledger records the stock's move from the
   previous close to 15:45 and from 15:40 to 15:45. If most fills were already falling at
   15:45, a short list scanned at 15:45 can carry the orders; if not, the trade does not
   exist for this account.
2. **How often it fills**, in calm and stressed markets, and the share of fills on days
   with ten or more (the research's "market" fills).

## Bars, set now

Read when 40 fills have settled, or on 2027-06-30, whichever comes first.

| Result | Then |
|---|---|
| Mean after costs ≥ +0.5% a trade **and** hedged mean > 0 **and** at least half the fills already down 1% from the previous close at 15:45 | Write a small live plan (owner's decision) |
| Mean after costs ≤ 0 | Retire |
| Anything else | Keep the ledger running for another 40 fills, then decide with no further extension |

No parameter is changed during the forward test. Signals are never removed after the fact.

## Not the holdout

The ledger reads sessions from 2026-12-14 on. It never reads 2023-11-09 to 2026-12-13 for
this rule. Those dates are the sealed holdout, and the owner alone opens it.

## Addition, 2026-12-14: corrections from the staff review

Made the day the forward test began, before any session was settled.

- **Every live fill.** A limit-on-close order at 98% of the 15:49 price, sent before the 15:50
  cut-off, fills whether or not the screens known only later pass: results due after the cut-off,
  the auction's size, the close inside the auction's prints, the 30% floor. Those fills are now
  settled too and reported on their own line ("Every order a limit-on-close would have filled"),
  beside the rule's. The bars are judged on the rule's line, as planned; the new line is what
  the orders themselves would have earned.
- **Results not checked.** A fill with no SEC number, or one the SEC has no record of, is settled
  as clean but marked, and the report counts them. A failed request leaves that fill for the
  next run instead of stopping the settlement of the rest.
- **Early closes** are not read (the rule's auction is 16:00), and a session not yet finished is
  refused with `--day`, so an unfinished day's bars are never cached.
