"""strategies/gap_reversal_open/HYPOTHESIS.md (committed f59f7cc before this was written): long
the 3 biggest relative gap-downs and short the 3 biggest gap-ups among large stocks, entered at
the checked open (the opening auction), out at 15:30 or the checked close.

    cd research/claude
    uv run python gap_reversal_open.py picks     # the names each session (no returns)
    uv run python gap_reversal_open.py search    # the 3 cells on 2012-2017
    uv run python gap_reversal_open.py test      # only cells that went forward, once each

Early closes (no 15:30 minute) are skipped, as in the other two plans.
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

FIRST = date(2012, 1, 3)
POSITION, NAMES, IMPACT, BORROW = 3_300.0, 3, 2e-4, 0.01 / 252
CELLS = {"all, 15:30": ("all", "1530"), "all, close": ("all", "close"),
         "attention, 15:30": ("attention", "1530")}  # fmt: skip
PERIODS = {"search": (FIRST, date(2017, 12, 29)), "test": (date(2018, 1, 2), END)}
OUT = ROOT / "gap_reversal_open"


def picks() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    full = sorted(full_sessions(FIRST, END))
    con = duckdb.connect()
    con.execute("set threads=10")
    con.execute("create table full_days(day date)")
    con.executemany("insert into full_days values (?)", [(d,) for d in full])
    con.execute(
        f"""copy (
            with hist as (
                select date as day, permaticker, symbol, category, open as vopen, close as vclose,
                       prev_close, marketcap_prev, adv20_prev, split_ratio, sessions_prior,
                       lag(prev_close) over w as prev2_close,
                       lag(volume) over w as vol_prev,
                       avg(volume) over (partition by permaticker order by date
                                         rows between 21 preceding and 2 preceding) as vol_mean20
                from read_parquet('{PANEL}')
                where date between DATE '2011-06-01' and DATE '{END}'
                window w as (partition by permaticker order by date)),
            u as (
                select h.*, s.pre_last, s.pre_low, s.o0930, s.h0930, s.l0930, s.o0935, s.o1530,
                       s.c1559, s.lo_close, s.hi_close,
                       s.pre_last / h.prev_close - 1 as gap,
                       h.vol_prev / nullif(h.vol_mean20, 0) as attention
                from hist h join read_parquet('{SNAP}/*.parquet') s using (day, symbol)
                where h.day between DATE '{FIRST}' and DATE '{END}'
                  and h.day in (select day from full_days) and h.{COMMON}
                  and h.marketcap_prev >= 2e9 and h.prev_close >= 10 and h.adv20_prev >= 2e7
                  and abs(ln(h.split_ratio)) < 1e-9 and h.sessions_prior >= 21
                  and s.pre_last is not null
                  and not (h.prev2_close > 0 and h.prev_close <= 0.9 * h.prev2_close)
                  and s.pre_low > 0.9 * h.prev_close
                  and not exists (select 1 from '{ROOT}/news.parquet' n
                                  where n.permaticker = h.permaticker and n.day = h.day
                                    and n.before_0925)
                qualify row_number() over (partition by h.day, h.permaticker
                                           order by h.symbol) = 1),
            days as (select day from u group by day having count(*) >= 20),
            v as (
                select u.*, gap - avg(gap) over (partition by u.day) as relative,
                       count(*) over (partition by u.day) as universe,
                       case when attention is null then 0
                            else ntile(5) over (partition by u.day
                                                order by attention desc nulls last) end
                         as attention_fifth
                from u join days using (day)),
            sets as (
                select 'all' as grp, * from v
                union all
                select 'attention' as grp, * from v where attention_fifth = 1),
            ranked as (
                select *, row_number() over (partition by grp, day order by relative, symbol)
                            as long_pos,
                          row_number() over (partition by grp, day order by relative desc, symbol)
                            as short_pos,
                          count(*) over (partition by grp, day) as in_set
                from sets)
            select grp, day, symbol, permaticker, universe, gap, relative, attention,
                   case when long_pos <= {NAMES} then 1 else -1 end as side,
                   vopen, o0930, h0930, l0930, o0935, o1530, vclose, c1559, lo_close, hi_close,
                   adv20_prev
            from ranked
            where in_set >= {2 * NAMES} and (long_pos <= {NAMES} or short_pos <= {NAMES})
            order by grp, day, side, relative) to '{OUT}/picks.parquet' (format parquet)"""
    )
    print(con.sql(
        f"""select grp, count(*) as picks, count(distinct day) as days,
                   median(universe) as median_universe, count(o0930) as with_open,
                   count(o1530) as with_1530
            from '{OUT}/picks.parquet' group by 1 order by 1"""
    ).fetchall())  # fmt: skip


def trades(mult: float, entry_rule: str = "auction") -> dict:
    """{(cell, leg): [(day, net, gross)]} at `mult` times every cost."""
    t = pq.read_table(OUT / "picks.parquet").to_pydict()
    close_px, _ = checked_close(t["vclose"], t["lo_close"], t["hi_close"], t["c1559"])
    out = defaultdict(list)
    for i, day in enumerate(t["day"]):
        o, d, adv = t["o0930"][i], t["side"][i], t["adv20_prev"][i]
        if entry_rule == "auction":
            if o is None:
                continue
            v = t["vopen"][i]
            ok = v is not None and t["l0930"][i] - 1e-9 <= v <= t["h0930"][i] + 1e-9
            entry = v if ok else o
            n = shares_for(POSITION, entry)
            side = "buy" if d > 0 else "sell"
            cost_in = fees(side, n, entry, auction=n) + IMPACT * n * entry
            fill = entry
        else:  # delay diagnostic: the 09:35 minute's open with the half-spread
            o35 = t["o0935"][i]
            if o35 is None:
                continue
            hs = half_spread(o35, adv)
            n = shares_for(POSITION, o35 * (1 + d * hs))
            fill = o35 * (1 + d * mult * hs)
            entry = o35
            cost_in = fees("buy" if d > 0 else "sell", n, fill, marketable=n)
        if n <= 0:
            continue
        borrow = BORROW * n * entry if d < 0 else 0.0
        back = "sell" if d > 0 else "buy"
        x_close = float(close_px[i])
        exits = {}
        if x_close == x_close:
            exits["close"] = (x_close, x_close, fees(back, n, x_close, auction=n))
        if t["o1530"][i] is not None:
            p = t["o1530"][i]
            hs = half_spread(p, adv)
            x = p * (1 - d * mult * hs)
            exits["1530"] = (p, x, fees(back, n, x, marketable=n))
        elif "close" in exits:
            exits["1530"] = exits["close"]
        for cell, (grp, exit_key) in CELLS.items():
            if grp != t["grp"][i] or exit_key not in exits:
                continue
            raw, x, cost_out = exits[exit_key]
            net = d * n * (x - fill) - mult * (cost_in + cost_out + borrow)
            gross = d * (raw / entry - 1)
            leg = "long" if d > 0 else "short"
            out[(cell, "both")].append((day, net, gross))
            out[(cell, leg)].append((day, net, gross))
    return out


def read_cell(rows: list, start: date, end: date) -> dict:
    days = sessions(start, end)
    pnl: dict[date, float] = defaultdict(float)
    gross = []
    for day, net, g in rows:
        if start <= day <= end:
            pnl[day] += net
            gross.append(g)
    r = reading(days, daily_series(days, pnl))
    r["trades"] = len(gross)
    r["gross_bp"] = 1e4 * float(np.mean(gross)) if gross else float("nan")
    return r


HEAD = (
    f"{'cell':18}{'trades':>7}{'gross':>8}{'net1x/d':>9}{'net2x/d':>9}{'t 1x':>7}{'Shp1x':>7}"
    f"{'$/yr 1x':>9}{'total 2x':>10}{'yrs+':>6}"
)


def line(name: str, r1: dict, r2: dict, extra: str = "") -> str:
    return (
        f"{name:18}{r1['trades']:>7}{r1['gross_bp']:>8.1f}{r1['mean']:>9.2f}{r2['mean']:>9.2f}"
        f"{r1['t']:>7.2f}{r1['sharpe']:>7.2f}{r1['per_year']:>9.0f}{r2['total']:>10.0f}"
        f"{r1['years_pos']:>4}/{len(r1['by_year'])}  {extra}"
    )


def checked_open_share(start: date, end: date) -> float:
    return duckdb.sql(
        f"""select avg((vopen between l0930 and h0930)::int) from '{OUT}/picks.parquet'
            where o0930 is not null and day between DATE '{start}' and DATE '{end}'"""
    ).fetchall()[0][0]


def search() -> list[str]:
    a, z = PERIODS["search"]
    one, two = trades(1), trades(2)
    print(f"search {a} to {z}; gross in bp a position, net in dollars a session (6 x $3,300)\n")
    print(HEAD + "  verdict")
    went = []
    for cell in CELLS:
        r1, r2 = read_cell(one[(cell, "both")], a, z), read_cell(two[(cell, "both")], a, z)
        ok = r1["t"] >= T_SEARCH and r2["total"] > 0
        if ok:
            went.append(cell)
        print(line(cell, r1, r2, "FORWARD" if ok else "no"))
        print("   by year, net 1x: " + ", ".join(f"{y} {v:+.0f}" for y, v in r1["by_year"].items()))
        for leg in ("long", "short"):
            q1, q2 = read_cell(one[(cell, leg)], a, z), read_cell(two[(cell, leg)], a, z)
            print(line(f"  {leg} leg", q1, q2))
    d1, d2 = trades(1, "delay"), trades(2, "delay")
    print("\ndelay diagnostic (all, 15:30, entered at the 09:35 minute; not in the family):")
    print(line("all, 09:35 entry", read_cell(d1[("all, 15:30", "both")], a, z),
               read_cell(d2[("all, 15:30", "both")], a, z)))  # fmt: skip
    print(f"\nvendor open within the 09:30 minute's range: {100 * checked_open_share(a, z):.1f}%")
    print(f"cells going forward: {went or 'none'}")
    return went


def test() -> None:
    went = search()
    if not went:
        print("no cell went forward: the test years are not read")
        return
    one, two = trades(1), trades(2)
    a, z = PERIODS["test"]
    for cell in went:
        r1, r2 = read_cell(one[(cell, "both")], a, z), read_cell(two[(cell, "both")], a, z)
        ok = r1["t"] >= 2.5 and r2["total"] > 0
        print(f"\n{cell}\n" + HEAD + "  test")
        print(line("test", r1, r2, "pass" if ok else "FAIL"))
        for leg in ("long", "short"):
            print(line(f"  {leg} leg", read_cell(one[(cell, leg)], a, z),
                       read_cell(two[(cell, leg)], a, z)))  # fmt: skip
        full1 = read_cell(one[(cell, "both")], FIRST, END)
        print(f"years positive 2012-2023: {full1['years_pos']}/{len(full1['by_year'])} (need 9);"
              f" $ a year 2018-2023 at 1x: {r1['per_year']:.0f} (need 2,000)")  # fmt: skip
        years = ", ".join(f"{y} {v:+.0f}" for y, v in full1["by_year"].items())
        print("   by year, net 1x: " + years)


if __name__ == "__main__":
    {"picks": picks, "search": search, "test": test}[sys.argv[1]]()
