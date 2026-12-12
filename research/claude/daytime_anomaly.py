"""strategies/daytime_anomaly/HYPOTHESIS.md (committed f59f7cc before this was written): each
month, score large stocks on return on equity, 60-day volatility, the change in shares and
accruals (point in time, Sharadar SF1 ART); every session buy the top 3 and short the bottom 3
from 09:45 to 15:30.

    cd research/claude
    uv run python daytime_anomaly.py scores   # the monthly picks (no returns)
    uv run python daytime_anomaly.py look     # the cheap first look: gross cell 1, 2010-2016
    uv run python daytime_anomaly.py search   # only if the look cleared 5 bp a day
    uv run python daytime_anomaly.py test     # only cells that went forward, once each
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date

import duckdb
import numpy as np
from round2_common import (
    COMMON,
    END,
    PANEL,
    ROOT,
    SNAP,
    STORE,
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
POSITION, NAMES, BORROW, LOOK_BAR = 3_300.0, 3, 0.01 / 252, 5.0
CELLS = ("long-short", "long only", "long-short, no first or last day")
PERIODS = {"search": (date(2010, 1, 4), date(2016, 12, 30)),
           "early": (FIRST, date(2009, 12, 31)),
           "late": (date(2017, 1, 3), END)}  # fmt: skip
OUT = ROOT / "daytime_anomaly"
SF1 = f"{STORE.root}/sharadar/sf1.parquet"
SPLITS = f"{STORE.root}/master/splits.parquet"


def scores() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    days = sessions(FIRST, END)
    firsts = [d for i, d in enumerate(days) if i == 0 or d.month != days[i - 1].month]
    con = duckdb.connect()
    con.execute("set threads=10")
    con.execute("create table rebal(day date)")
    con.executemany("insert into rebal values (?)", [(d,) for d in firsts])
    con.execute(
        f"""create table art as
            select ticker, datekey, reportperiod, netinccmnusd, equityusd, assets, ncfo, sharesbas
            from '{SF1}' where dimension = 'ART' and datekey < DATE '{END}'"""
    )
    con.execute(
        f"""copy (
            with p as (
                select date as day, permaticker, symbol, ticker, category, marketcap_prev,
                       prev_close, adv20_prev, sessions_prior,
                       stddev_samp(close / prev_close - 1) over w as vol,
                       count(close / prev_close - 1) over w as vol_n
                from read_parquet('{PANEL}')
                where date between DATE '2003-01-01' and DATE '{END}'
                window w as (partition by permaticker order by date
                             rows between 60 preceding and 1 preceding)),
            u as (
                select p.* from p join rebal r using (day)
                where {COMMON} and marketcap_prev >= 2e9 and prev_close >= 10
                  and adv20_prev >= 2e7 and sessions_prior >= 61 and vol_n = 60
                qualify row_number() over (partition by day, permaticker order by symbol) = 1),
            latest as (
                select u.day, u.permaticker, a.datekey, a.reportperiod, a.netinccmnusd,
                       a.equityusd, a.assets, a.ncfo, a.sharesbas
                from u join art a on a.ticker = u.ticker and a.datekey < u.day
                qualify row_number() over (partition by u.day, u.permaticker
                                           order by a.datekey desc, a.reportperiod desc) = 1),
            year_ago as (
                select l.day, l.permaticker, a.sharesbas as shares_before, a.datekey as dk_before
                from latest l join u using (day, permaticker)
                join art a on a.ticker = u.ticker and a.datekey < l.day
                 and a.reportperiod between l.reportperiod - interval 380 day
                                        and l.reportperiod - interval 350 day
                qualify row_number() over (partition by l.day, l.permaticker
                                           order by a.datekey desc) = 1),
            split_between as (
                select y.day, y.permaticker, exp(sum(ln(s.ratio))) as factor
                from year_ago y join latest l using (day, permaticker)
                join '{SPLITS}' s on s.permaticker = y.permaticker
                 and s.date > y.dk_before and s.date <= l.datekey and s.ratio > 0
                group by 1, 2),
            inputs as (
                select u.day, u.permaticker, u.symbol, u.ticker, u.vol,
                       l.netinccmnusd / l.equityusd as roe,
                       ln(l.sharesbas / (y.shares_before * coalesce(sb.factor, 1))) as dshares,
                       (l.netinccmnusd - l.ncfo) / l.assets as accruals
                from u join latest l using (day, permaticker)
                join year_ago y using (day, permaticker)
                left join split_between sb using (day, permaticker)
                where l.equityusd > 0 and l.assets > 0 and l.sharesbas > 0
                  and y.shares_before > 0 and l.netinccmnusd is not null
                  and l.ncfo is not null),
            scored as (
                select *, (percent_rank() over (partition by day order by roe)
                           + percent_rank() over (partition by day order by vol desc)
                           + percent_rank() over (partition by day order by dshares desc)
                           + percent_rank() over (partition by day order by accruals desc)) / 4
                            as score,
                          count(*) over (partition by day) as scored_names
                from inputs),
            ranked as (
                select *, row_number() over (partition by day order by score desc, permaticker)
                            as top_pos,
                          row_number() over (partition by day order by score, permaticker)
                            as bottom_pos
                from scored)
            select day as rebalance, permaticker, symbol, ticker, roe, vol, dshares, accruals,
                   score, scored_names,
                   case when top_pos <= {NAMES} then 1 else -1 end as side
            from ranked where top_pos <= {NAMES} or bottom_pos <= {NAMES}
            order by rebalance, side desc, score desc) to '{OUT}/picks.parquet' (format parquet)"""
    )
    print(con.sql(
        f"""select year(rebalance) as y, count(distinct rebalance) as months,
                   median(scored_names) as scored, count(*) as picks
            from '{OUT}/picks.parquet' group by 1 order by 1"""
    ).fetchall())  # fmt: skip


def daily() -> dict:
    """Every pick on every full session of its month, with the prices it trades at."""
    days = sessions(FIRST, END)
    full = full_sessions(FIRST, END)
    month_of = {}
    firsts = [d for i, d in enumerate(days) if i == 0 or d.month != days[i - 1].month]
    for i, r in enumerate(firsts):
        nxt = firsts[i + 1] if i + 1 < len(firsts) else date(2100, 1, 1)
        for d in days:
            if r <= d < nxt:
                month_of[d] = r
    edge = set(firsts)  # first session of each month
    for i, d in enumerate(days[:-1]):
        if days[i + 1].month != d.month:
            edge.add(d)  # last session of each complete month
    con = duckdb.connect()
    con.execute("set threads=10")
    con.execute("create table cal(day date, rebalance date)")
    con.executemany(
        "insert into cal values (?, ?)", [(d, r) for d, r in month_of.items() if d in full]
    )
    t = (
        con.sql(
            f"""select c.day, k.side, k.permaticker, p.symbol, p.adv20_prev, p.close as vclose,
                   s.o0945, s.o1530, s.c1559, s.lo_close, s.hi_close
            from cal c join '{OUT}/picks.parquet' k on k.rebalance = c.rebalance
            join read_parquet('{PANEL}') p on p.permaticker = k.permaticker and p.date = c.day
            join read_parquet('{SNAP}/*.parquet') s on s.day = c.day and s.symbol = p.symbol
            qualify row_number() over (partition by c.day, k.permaticker order by p.symbol) = 1
            order by c.day, k.side desc"""
        )
        .to_arrow_table()
        .to_pydict()
    )
    t["edge"] = [d in edge for d in t["day"]]
    return t


def trades(t: dict, mult: float) -> dict:
    """{(cell, leg): [(day, net, gross)]} at `mult` times every cost."""
    close_px, _ = checked_close(t["vclose"], t["lo_close"], t["hi_close"], t["c1559"])
    out = defaultdict(list)
    for i, day in enumerate(t["day"]):
        o, d, adv = t["o0945"][i], t["side"][i], t["adv20_prev"][i]
        if o is None:
            continue
        hs = half_spread(o, adv)
        n = shares_for(POSITION, o * (1 + d * hs))
        if n <= 0:
            continue
        fill = o * (1 + d * mult * hs)
        cost = fees("buy" if d > 0 else "sell", n, fill, marketable=n)
        back = "sell" if d > 0 else "buy"
        if t["o1530"][i] is not None:
            raw = t["o1530"][i]
            hx = half_spread(raw, adv)
            x = raw * (1 - d * mult * hx)
            cost += fees(back, n, x, marketable=n)
        else:
            raw = x = float(close_px[i])
            if raw != raw:
                continue
            cost += fees(back, n, x, auction=n)
        borrow = BORROW * n * o if d < 0 else 0.0
        net = d * n * (x - fill) - mult * (cost + borrow)
        gross = d * (raw / o - 1)
        leg = "long" if d > 0 else "short"
        out[("long-short", leg)].append((day, net, gross))
        if d > 0:
            out[("long only", leg)].append((day, net, gross))
        if not t["edge"][i]:
            out[("long-short, no first or last day", leg)].append((day, net, gross))
    return out


def look() -> float:
    """Gross cell 1 on 2010-2016: mean over sessions of (mean long - mean short), in bp."""
    a, z = PERIODS["search"]
    t = daily()
    by_day = defaultdict(lambda: {1: [], -1: []})
    for i, day in enumerate(t["day"]):
        if not a <= day <= z or t["o0945"][i] is None or t["o1530"][i] is None:
            continue
        by_day[day][t["side"][i]].append(t["o1530"][i] / t["o0945"][i] - 1)
    spread = [np.mean(v[1]) - np.mean(v[-1]) for v in by_day.values() if v[1] and v[-1]]
    bp = 1e4 * float(np.mean(spread))
    se = 1e4 * float(np.std(spread, ddof=1) / len(spread) ** 0.5)
    longs = 1e4 * float(np.mean([np.mean(v[1]) for v in by_day.values() if v[1]]))
    shorts = 1e4 * float(np.mean([np.mean(v[-1]) for v in by_day.values() if v[-1]]))
    print(f"cheap first look, {a} to {z}, 09:45 open to 15:30 open, no costs")
    print(f"sessions {len(spread)}; long-short {bp:+.2f} bp a day (se {se:.2f}); "
          f"longs {longs:+.2f} bp, shorts {shorts:+.2f} bp")  # fmt: skip
    verdict = "clears" if bp >= LOOK_BAR else "is under"
    print(f"the look {verdict} the {LOOK_BAR:.0f} bp bar")
    return bp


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


def both(rows: dict, cell: str) -> list:
    return rows[(cell, "long")] + rows[(cell, "short")]


HEAD = (
    f"{'cell':34}{'trades':>7}{'gross':>8}{'net1x/d':>9}{'net2x/d':>9}{'t 1x':>7}"
    f"{'$/yr 1x':>9}{'total 2x':>10}{'yrs+':>6}"
)


def line(name: str, r1: dict, r2: dict, extra: str = "") -> str:
    return (
        f"{name:34}{r1['trades']:>7}{r1['gross_bp']:>8.1f}{r1['mean']:>9.2f}{r2['mean']:>9.2f}"
        f"{r1['t']:>7.2f}{r1['per_year']:>9.0f}{r2['total']:>10.0f}"
        f"{r1['years_pos']:>4}/{len(r1['by_year'])}  {extra}"
    )


def search() -> list[str]:
    if look() < LOOK_BAR:
        print("stopped at the cheap look, as the plan says: nothing else is read")
        return []
    a, z = PERIODS["search"]
    t = daily()
    one, two = trades(t, 1), trades(t, 2)
    print(f"\nsearch {a} to {z}\n" + HEAD + "  verdict")
    went = []
    for cell in CELLS:
        r1, r2 = read_cell(both(one, cell), a, z), read_cell(both(two, cell), a, z)
        ok = r1["t"] >= T_SEARCH and r2["total"] > 0
        if ok:
            went.append(cell)
        print(line(cell, r1, r2, "FORWARD" if ok else "no"))
    print(f"cells going forward: {went or 'none'}")
    return went


def test() -> None:
    went = search()
    if not went:
        print("no cell went forward: the test years are not read")
        return
    t = daily()
    one, two = trades(t, 1), trades(t, 2)
    for cell in went:
        print(f"\n{cell}\n" + HEAD + "  test")
        for period in ("early", "late"):
            a, z = PERIODS[period]
            r1, r2 = read_cell(both(one, cell), a, z), read_cell(both(two, cell), a, z)
            ok = r1["t"] >= 2.0 and r2["total"] > 0
            print(line(period, r1, r2, "pass" if ok else "FAIL"))
        full1 = read_cell(both(one, cell), FIRST, END)
        late = read_cell(both(one, cell), *PERIODS["late"])
        print(f"years positive 2003-2023: {full1['years_pos']}/{len(full1['by_year'])} (need 15);"
              f" $ a year 2017-2023 at 1x: {late['per_year']:.0f} (need 2,000)")  # fmt: skip


if __name__ == "__main__":
    {"scores": scores, "look": look, "search": search, "test": test}[sys.argv[1]]()
