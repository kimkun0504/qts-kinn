"""strategies/eod_reversal/HYPOTHESIS.md (committed f59f7cc before this was written): buy the
5 biggest losers from the prior close to 15:00 in a size band at the 15:30 minute's high, sell
at the checked close.

    cd research/claude
    uv run python round2_data.py news && uv run python round2_data.py collect
    uv run python eod_reversal.py picks     # the names each cell buys each session (no returns)
    uv run python eod_reversal.py search    # the 3 cells on 2010-2016
    uv run python eod_reversal.py test      # only cells that went forward, once each
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date

import duckdb
import numpy as np
import pyarrow.parquet as pq
from round2_common import (
    COMMON,
    END,
    PANEL,
    ROOT,
    SNAP,
    T_SEARCH,
    checked_close,
    daily_series,
    fees,
    full_sessions,
    half_spread,
    reading,
    sessions,
    shares_for,
)

FIRST = date(2003, 9, 10)
POSITION, NAMES = 4_000.0, 5
CELLS = ("$2B+", "$300M-$2B", "under $300M")
PERIODS = {"search": (date(2010, 1, 4), date(2016, 12, 30)),
           "early": (FIRST, date(2009, 12, 31)),
           "late": (date(2017, 1, 3), END)}  # fmt: skip
OUT = ROOT / "eod_reversal"


def picks() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    days = sessions(FIRST, END)
    full = sorted(full_sessions(FIRST, END))
    con = duckdb.connect()
    con.execute("set threads=10")
    con.execute("create table sess(day date, prev date)")
    con.executemany("insert into sess values (?, ?)", list(zip(days[1:], days[:-1], strict=True)))
    con.execute("create table full_days(day date)")
    con.executemany("insert into full_days values (?)", [(d,) for d in full])
    con.execute(
        f"""copy (
            with pan as (
                select date as day, permaticker, symbol, close as vclose, prev_close,
                       marketcap_prev, adv20_prev
                from read_parquet('{PANEL}')
                where date between DATE '{FIRST}' and DATE '{END}' and {COMMON}
                  and prev_close >= 5 and adv20_prev >= 1e7 and marketcap_prev is not null
                  and abs(ln(split_ratio)) < 1e-9 and sessions_prior >= 20
                  and date in (select day from full_days)),
            news as (
                select n.permaticker, n.day from '{ROOT}/news.parquet' n where n.before_1500
                union
                select n.permaticker, s.day from '{ROOT}/news.parquet' n
                join sess s on s.prev = n.day),
            u as (
                select pan.*, s.p1500, s.o1530, s.h1530, s.l1530, s.c1559, s.lo_close,
                       s.hi_close, s.p1500 / pan.prev_close - 1 as signal,
                       case when pan.marketcap_prev >= 2e9 then '{CELLS[0]}'
                            when pan.marketcap_prev >= 3e8 then '{CELLS[1]}'
                            else '{CELLS[2]}' end as cell
                from pan join read_parquet('{SNAP}/*.parquet') s using (day, symbol)
                where s.p1500 is not null
                  and not exists (select 1 from news n
                                  where n.permaticker = pan.permaticker and n.day = pan.day)
                qualify row_number() over (partition by pan.day, pan.permaticker
                                           order by pan.symbol) = 1),
            ranked as (
                select *, row_number() over (partition by day, cell order by signal, symbol)
                            as pos,
                          count(*) over (partition by day, cell) as eligible
                from u)
            select * from ranked where pos <= least({NAMES}, floor(eligible / 10))
            order by day, cell, pos) to '{OUT}/picks.parquet' (format parquet)"""
    )
    print(con.sql(
        f"""select cell, count(*) as picks, count(o1530) as with_1530,
                   count(distinct day) as days, median(eligible) as median_eligible
            from '{OUT}/picks.parquet' group by 1 order by 1"""
    ).fetchall())  # fmt: skip


def trades(mult: float, fill: str = "high") -> dict:
    """Net profit of every pick that had a 15:30 trade, at `mult` times every cost."""
    t = pq.read_table(OUT / "picks.parquet").to_pydict()
    exit_px, passed = checked_close(t["vclose"], t["lo_close"], t["hi_close"], t["c1559"])
    rows = defaultdict(list)
    for i, day in enumerate(t["day"]):
        o, h = t["o1530"][i], t["h1530"][i]
        if o is None or exit_px[i] != exit_px[i]:
            continue
        x = float(exit_px[i])
        if fill == "high":
            base = h
            entry = o + mult * (h - o)
        else:  # diagnostic: the 15:30 open plus the platform's half-spread
            hs = half_spread(o, t["adv20_prev"][i])
            base, entry = o * (1 + hs), o * (1 + mult * hs)
        n = shares_for(POSITION, base)
        if n <= 0:
            continue
        cost = fees("buy", n, entry, marketable=n) + fees("sell", n, x, auction=n)
        net = n * (x - entry) - mult * cost
        rows[t["cell"][i]].append((day, net, x / o - 1, bool(passed[i])))
    return rows


def read_cell(rows: list, start: date, end: date) -> dict:
    days = sessions(start, end)
    pnl: dict[date, float] = defaultdict(float)
    gross, passed = [], []
    for day, net, g, ok in rows:
        if start <= day <= end:
            pnl[day] += net
            gross.append(g)
            passed.append(ok)
    r = reading(days, daily_series(days, pnl))
    r["trades"] = len(gross)
    r["gross_bp"] = 1e4 * float(np.mean(gross)) if gross else float("nan")
    r["close_passed"] = float(np.mean(passed)) if passed else float("nan")
    return r


def line(name: str, r1: dict, r2: dict, extra: str = "") -> str:
    return (
        f"{name:12}{r1['trades']:>7}{r1['gross_bp']:>8.1f}{r1['mean']:>9.2f}{r2['mean']:>9.2f}"
        f"{r1['t']:>7.2f}{r1['sharpe']:>7.2f}{r1['per_year']:>9.0f}{r2['total']:>10.0f}"
        f"{r1['years_pos']:>4}/{len(r1['by_year'])}{100 * r1['close_passed']:>6.0f}%  {extra}"
    )


HEAD = (
    f"{'cell':12}{'trades':>7}{'gross':>8}{'net1x/d':>9}{'net2x/d':>9}{'t 1x':>7}{'Shp1x':>7}"
    f"{'$/yr 1x':>9}{'total 2x':>10}{'yrs+':>6}{'close':>7}"
)


def search() -> list[str]:
    a, z = PERIODS["search"]
    one, two = trades(1), trades(2)
    d1, d2 = trades(1, "spread"), trades(2, "spread")
    print(f"search {a} to {z}; gross in bp a trade, net in dollars a session ($20,000 a cell)\n")
    print(HEAD + "  verdict")
    went = []
    for cell in CELLS:
        r1, r2 = read_cell(one[cell], a, z), read_cell(two[cell], a, z)
        ok = r1["t"] >= T_SEARCH and r2["total"] > 0
        if ok:
            went.append(cell)
        print(line(cell, r1, r2, "FORWARD" if ok else "no"))
        print("   by year, net 1x: " + ", ".join(f"{y} {v:+.0f}" for y, v in r1["by_year"].items()))
    print("\nfill diagnostic (15:30 open + platform half-spread; not in the family):")
    for cell in CELLS:
        r1, r2 = read_cell(d1[cell], a, z), read_cell(d2[cell], a, z)
        print(line(cell, r1, r2))
    print(f"\ncells going forward: {went or 'none'}")
    return went


def test() -> None:
    went = search()
    if not went:
        print("no cell went forward: the test years are not read")
        return
    one, two = trades(1), trades(2)
    for cell in went:
        print(f"\n{cell}\n" + HEAD + "  test")
        for period in ("early", "late"):
            a, z = PERIODS[period]
            r1, r2 = read_cell(one[cell], a, z), read_cell(two[cell], a, z)
            ok = r1["t"] >= 2.0 and r2["total"] > 0
            print(line(period, r1, r2, "pass" if ok else "FAIL"))
        full1 = read_cell(one[cell], FIRST, END)
        late = read_cell(one[cell], *PERIODS["late"])
        print(f"years positive 2003-2023: {full1['years_pos']}/{len(full1['by_year'])} (need 15);"
              f" $ a year 2017-2023 at 1x: {late['per_year']:.0f} (need 2,000)")  # fmt: skip
        print(
            "   by year, net 1x: " + ", ".join(f"{y} {v:+.0f}" for y, v in full1["by_year"].items())
        )


if __name__ == "__main__":
    {"picks": picks, "search": search, "test": test}[sys.argv[1]]()
