# Closing bids: the one holdout run

Written 2026-12-14, before the holdout (2023-11-09 on) has been read for this rule. The owner
chose to read the holdout for the three leads (closing_bids, premarket_fade, after_hours long)
instead of waiting for the paper ledgers. The rule and its bar are frozen here and in
`configs/holdout.yaml`.

## The rule, unchanged from the research

From [REPORT.md](REPORT.md): the cell that went to the tests: $2B and over, close 2% or more under the 15:49 price, no results due, bought at the official close and sold at the next open. The code is `kinn.lead_run`, which uses the readings that
tests hold to the research's (`kinn.closing_bids_paper`).

Needs the SEC's results 8-Ks for the holdout (to skip stocks reporting that evening or the next morning): `tools/owner/download_edgar_times_holdout.py`, run once by the owner, before the run.

## How it is read

The owner runs it once, on the unsealed build:

    uv run kinn lead closing_bids --config holdout --unseal

Before that, the rehearsal on 2018 to 2022 (years the research already read) runs the same code
as a scratch run, not counted: `uv run kinn lead closing_bids --config rehearsal --scratch`. It must
reproduce the research's figures for those years (1,521 fills, +1.35% a trade, weekly t 1.37) within a few trades and a few
hundredths of a percent. If it does not, the holdout is not run until the difference is
explained.

## Verdict, set now

Costs as the research: the auction allowance and commission each way. At 1x:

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
