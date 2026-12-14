# Premarket fade: the one holdout run

Written 2026-12-14, before the holdout (2023-11-09 on) has been read for this rule. The owner
chose to read the holdout for the three leads (closing_bids, premarket_fade, after_hours long)
instead of waiting for the paper ledgers. The rule and its bar are frozen here and in
`configs/holdout.yaml`.

## The rule, unchanged from the research

From [REPORT.md](REPORT.md): the one cell that met the search bar: $50M to $300M, up 50% or more at 09:28 with $50,000 traded before, sold short at the low of the 09:28 minute and bought back at the official close. The code is `kinn.lead_run`, which uses the readings that
tests hold to the research's (`kinn.premarket_fade_paper`).

Needs only minute bars and the panel, which the unsealed build holds. Borrow is not known for any year; a pass still has to show borrow on paper (PAPER.md).

## How it is read

The owner runs it once, on the unsealed build:

    uv run kinn lead premarket_fade --config holdout --unseal

Before that, the rehearsal on 2018 to 2022 (years the research already read) runs the same code
as a scratch run, not counted: `uv run kinn lead premarket_fade --config rehearsal --scratch`. It must
reproduce the research's figures for those years (382 trades, +6.27% a trade, weekly t 3.92) within a few trades and a few
hundredths of a percent. If it does not, the holdout is not run until the difference is
explained.

## Verdict, set now

Costs as the research: commission each way and the auction allowance on the close; no borrow fee, as the research. At 1x:

| | Bar |
|---|---|
| Trades | 50 or more; fewer is **too thin**, not a pass |
| Mean after costs | +0.5% a trade or more |
| Weekly t | 2.5 or more |
| Holdout years positive | 2 of 3 or more (2023-11-09 to 2024-11-08, to 2025-11-08, to the end) |

**Pass** means all four. Anything else is a **fail**, and the lead is retired as a historical
rule; its paper ledger may keep running only as a record. The run also shows the result at 2x
the allowance and spread (AGENTS.md); a pass that turns negative at 2x is reported as fragile.
Against decision 0017 (+1.0% a trade at 2x), a pass that falls short is reported as such.

No parameter is chosen after the holdout is read. A second look at the holdout for this
family is not clean and is reported as a second look.

## What a pass is worth

One clean look, on about three years. It moves the rule from a lead to a candidate for paper
trading with real orders (its PAPER.md), not to live trading.
