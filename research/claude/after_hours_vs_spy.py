"""The after-hours long against holding SPY, 2005 to 20 October 2023 (research years only;
nothing here reads the holdout). Reads the scratch run made with configs/history.yaml and SPY's
daily bars; starts no run. Every trade is also charged the entry cost the tick sample measured
(FILLS.md), so the figures are what the fills support, not the 1x allowance alone.

    uv run python research/claude/after_hours_vs_spy.py

SPY here is price only (the store's bars are not dividend-adjusted): add roughly 2% a year.
"""

from __future__ import annotations

from datetime import date

import duckdb
import numpy as np

from kinn import after_hours_paper as ahp
from kinn.core.settings import load_settings
from kinn.data.store import DataStore

RUN = "20261214T150617Z_claude_after_hours_1982c587"
FILL_COST = ahp.FILL_COST  # FILLS.md: measured mean entry cost over the assumed price
PER_TRADE = 2_000.0
START, END = date(2004, 1, 2), date(2023, 10, 20)
RECESSIONS = ((date(2007, 12, 1), date(2009, 6, 30)), (date(2020, 2, 1), date(2020, 4, 30)))


def main() -> None:
    s = load_settings()
    trades = duckdb.sql(
        f"select day, net from '{s.runs_dir / RUN}/trades.parquet' order by day"
    ).fetchall()
    spy = DataStore(s).daily(START, END, symbols=["SPY"]).to_pylist()
    days = [r["date"] for r in spy]
    close = np.array([r["close"] for r in spy], dtype=float)
    opens = np.array([r["open"] for r in spy], dtype=float)
    at = {d: i for i, d in enumerate(days)}
    peak = np.maximum.accumulate(close)
    drawdown = close / peak - 1
    ret60 = {d: close[i] / close[i - 60] - 1 for i, d in enumerate(days) if i >= 60}
    overnight = {d: opens[i + 1] / close[i] - 1 for i, d in enumerate(days[:-1])}

    net = np.array([t[1] - FILL_COST for t in trades])
    day = [t[0] for t in trades]
    per_night: dict[date, int] = {}
    for d in day:
        per_night[d] = per_night.get(d, 0) + 1
    most = max(per_night.values())
    print(
        f"{len(net)} trades, {len(per_night)} evenings with a signal, at most {most} in one "
        f"evening; mean {100 * net.mean():+.2f}% a trade after the measured fill cost"
    )
    capital = most * PER_TRADE
    print(
        f"\nAccount: ${capital:,.0f} (enough for {most} trades of ${PER_TRADE:,.0f} on one "
        f"evening); cash idle otherwise. SPY: the same ${capital:,.0f} held all along."
    )
    print("\n| Year | Trades | Strategy $ | On account | SPY price | SPY $ |")
    print("|---|---|---|---|---|---|")

    total, spy_total = 0.0, 0.0
    for y in range(2005, 2024):
        mask = np.array([d.year == y for d in day])
        pnl = float(net[mask].sum() * PER_TRADE)
        idx = [i for i, d in enumerate(days) if d.year == y]
        first = idx[0] - 1
        spy_ret = close[idx[-1]] / close[first] - 1
        total += pnl
        spy_total += spy_ret * capital
        print(
            f"| {y} | {mask.sum()} | {pnl:+,.0f} | {100 * pnl / capital:+.1f}% | "
            f"{100 * spy_ret:+.1f}% | {spy_ret * capital:+,.0f} |"
        )
    print(f"\nTotal, simple (no compounding): strategy {total:+,.0f}, SPY {spy_total:+,.0f}")

    def line(name: str, mask: np.ndarray) -> None:
        part = net[mask]
        if not len(part):
            print(f"| {name} | 0 | | | |")
            return
        win = (part > 0).mean()
        print(
            f"| {name} | {len(part)} | {100 * part.mean():+.2f}% | {100 * np.median(part):+.2f}% "
            f"| {100 * win:.0f}% |"
        )

    print("\n| SPY's state on the trade's evening | Trades | Mean | Median | Winners |")
    print("|---|---|---|---|---|")
    dd = np.array([drawdown[at[d]] for d in day])
    r60 = np.array([ret60.get(d, np.nan) for d in day])
    rec = np.array([any(a <= d <= b for a, b in RECESSIONS) for d in day])
    line("All", np.ones(len(net), bool))
    line("Within 5% of its high", dd > -0.05)
    line("5-10% below its high", (dd <= -0.05) & (dd > -0.10))
    line("Correction, 10-20% below", (dd <= -0.10) & (dd > -0.20))
    line("Bear market, 20%+ below", dd <= -0.20)
    line("Down over the past 60 days", r60 < 0)
    line("Down 10%+ over the past 60 days", r60 < -0.10)
    line("NBER recession (2007-09, 2020)", rec)
    for name, a, b in (
        ("2008 crash (Sep 2008-Mar 2009)", date(2008, 9, 1), date(2009, 3, 31)),
        ("2011 sell-off (Jul-Oct 2011)", date(2011, 7, 1), date(2011, 10, 31)),
        ("2015-16 sell-off (Aug 15-Feb 16)", date(2015, 8, 1), date(2016, 2, 29)),
        ("Q4 2018", date(2018, 10, 1), date(2018, 12, 31)),
        ("Covid crash (Feb-Mar 2020)", date(2020, 2, 19), date(2020, 3, 31)),
        ("2022 bear market", date(2022, 1, 3), date(2022, 10, 12)),
    ):
        line(name, np.array([a <= d <= b for d in day]))

    spy_night = np.array([overnight.get(d, np.nan) for d in day])
    ok = ~np.isnan(spy_night)
    corr = np.corrcoef(net[ok], spy_night[ok])[0, 1]
    beta = np.polyfit(spy_night[ok], net[ok], 1)[0]
    print(
        f"\nWith SPY's own overnight move (close to next open) the same night: "
        f"correlation {corr:.2f}, beta {beta:.2f}"
    )


if __name__ == "__main__":
    main()
