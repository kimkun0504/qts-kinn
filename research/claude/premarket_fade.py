"""strategies/premarket_fade/HYPOTHESIS.md: a stock up 20% or more before the open, sold
short at 09:28 and bought back six ways.

    cd research/claude
    uv run python premarket_fade.py scan --budget 150 --workers 3
    uv run python premarket_fade.py collect 2005 2023
    uv run python premarket_fade.py collect 2021 2023 redo
    uv run python premarket_fade.py search
    uv run python premarket_fade.py test up50 micro dip10
"""

from __future__ import annotations

import argparse
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from swing_earnings import weekly

from kinn.core.settings import load_settings
from kinn.data.store import DataStore

START, END = date(2005, 1, 3), date(2023, 10, 13)
READ, OPEN, TEN, CLOSE = 568, 570, 600, 960
MIN_MOVE, MIN_DOLLARS, MIN_PRICE = 0.20, 50000.0, 1.0
MOVES = {"up20": (0.20, 0.50), "up50": (0.50, 1e9)}
SIZES = {"micro": (0.0, 5e7), "small": (5e7, 3e8), "larger": (3e8, 1e18)}
DIPS = {
    "dip5": (0.05, None),
    "dip10": (0.10, None),
    "dip5_stop10": (0.05, 0.10),
    "dip10_stop20": (0.10, 0.20),
}
EXITS = ("ten", "close", *DIPS)
PERIODS = {
    "search": (2010, 2017),
    "early": (2005, 2009),
    "late": (2018, 2022),
    "check": (2023, 2023),
}
BAR = {"search": (150, 0.01, 3.0, 6), "test": (50, 0.005, 2.5, 4)}


def folder() -> Path:
    out = load_settings().data_dir / "research" / "premarket_fade"
    out.mkdir(parents=True, exist_ok=True)
    return out


def month_job(job: dict) -> str | None:
    if time.time() > job["deadline"]:
        return None
    out = Path(job["out"])
    files = ", ".join(f"'{f}'" for f in job["files"])
    days = ", ".join(f"DATE '{d}'" for d in job["days"])
    con = duckdb.connect()
    con.execute("set threads=1; set memory_limit='700MB'")
    tmp = out / f"{job['month']}.tmp"
    con.execute(
        f"""copy (
            with pre as (
                select cast(bar_start as date) as day, symbol, arg_max(close, minute_et) as last,
                       sum(close * volume) as dollars, count(*) as bars
                from read_parquet([{files}]) where minute_et < {READ}
                group by 1, 2 having sum(close * volume) >= {MIN_DOLLARS})
            select p.date as day, p.symbol, p.permaticker, p.marketcap_prev as mcap,
                   p.adv20_prev as adv, p.prev_close, p.close as official, a.last, a.dollars,
                   a.bars, a.last / p.prev_close - 1 as move
            from read_parquet('{job["panel"]}/panel/*.parquet') p
            join pre a on a.day = p.date and a.symbol = p.symbol
            where p.date in ({days}) and p.prev_close >= {MIN_PRICE} and a.last >= {MIN_PRICE}
              and p.marketcap_prev is not null and p.close > 0
              and p.category like '%Common Stock%' and a.last >= {1 + MIN_MOVE} * p.prev_close
            order by 1, 2) to '{tmp}' (format parquet)"""
    )
    tmp.replace(out / f"{job['month']}.parquet")
    return job["month"]


def scan(budget: float, workers: int) -> None:
    store = DataStore(load_settings())
    months: dict[str, dict] = {}
    for row in store.calendar(START, END).to_pylist():
        d = row["date"]
        if row["close_minute_et"] != CLOSE:
            continue
        path = store.bars_root / "minute" / f"year={d.year}" / f"{d.isoformat()}.parquet"
        if path.exists():
            month = months.setdefault(d.isoformat()[:7], {"files": [], "days": []})
            month["files"].append(str(path))
            month["days"].append(d.isoformat())
    out = folder() / "signals"
    out.mkdir(exist_ok=True)
    pending = [m for m in months if not (out / f"{m}.parquet").exists()]
    deadline = time.time() + budget
    jobs = [{"month": m, **months[m], "out": str(out), "panel": str(store.root), "deadline": deadline}
            for m in pending]  # fmt: skip
    with ProcessPoolExecutor(workers) as pool:
        done = sum(r is not None for r in pool.map(month_job, jobs))
    print(f"months {len(months)}, done now {done}, pending {len(pending) - done}", flush=True)


def resting(
    entry: float, high: np.ndarray, low: np.ndarray, dip: float, stop: float | None
) -> tuple[float | None, int]:
    limit = entry * (1 - dip)
    filled = np.flatnonzero(low < limit)
    first = int(filled[0]) if len(filled) else len(low)
    if stop is not None:
        hit = np.flatnonzero(high >= entry * (1 + stop))
        if len(hit) and hit[0] <= first:
            return float(high[hit[0]]), 2
    return (limit, 1) if first < len(low) else (None, 0)


def trade(
    minute: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    price: np.ndarray,
    volume: np.ndarray,
    official: float,
) -> dict | None:
    at = np.flatnonzero((minute >= READ) & (minute < OPEN))
    before = np.flatnonzero(minute < READ)
    if not len(at) or not len(before):
        return None
    e = int(at[0])
    entry = float(low[e])
    if entry <= 0:
        return None
    later = np.flatnonzero((np.arange(len(minute)) > e) & (minute < CLOSE))
    after_ten = np.flatnonzero((minute >= TEN) & (minute < CLOSE))
    row = {"entry": entry, "last": float(price[before[-1]]), "entry_dollars": float(price[e] * volume[e]),
        "entry_last": float(price[e]),
           "pre_dollars": float(np.dot(price[before], volume[before])),
           "ten": 1 - (float(high[after_ten[0]]) if len(after_ten) else official) / entry,
           "ten_auction": not len(after_ten), "close": 1 - official / entry, "close_auction": True}  # fmt: skip
    for name, (dip, stop) in DIPS.items():
        paid, how = resting(entry, high[later], low[later], dip, stop)
        row[name] = 1 - (official if paid is None else paid) / entry
        row[f"{name}_auction"] = how == 0
        row[f"{name}_how"] = how
    return row


def collect(first: int, last: int, redo: bool = False) -> None:
    store = DataStore(load_settings())
    out = folder()
    signals = (
        duckdb.sql(f"select * from read_parquet('{out}/signals/*.parquet') order by day, symbol")
        .to_arrow_table()
        .to_pylist()
    )
    by_day = defaultdict(list)
    for row in signals:
        by_day[row["day"]].append(row)
    for year in range(first, last + 1):
        target = out / f"trades_{year}.parquet"
        if target.exists() and not redo:
            continue
        found = []
        for day in sorted(d for d in by_day if d.year == year):
            rows = by_day[day]
            bars = store.minute(day, symbols=[r["symbol"] for r in rows],
                                columns="symbol, minute_et, high, low, close, volume")  # fmt: skip
            symbol = bars.column("symbol").to_pylist()
            cols = {
                n: bars.column(n).to_numpy(zero_copy_only=False).astype(float)
                for n in ("minute_et", "high", "low", "close", "volume")
            }
            where: dict = {}
            for i, s in enumerate(symbol):
                where.setdefault(s, [i, i])[1] = i
            for r in rows:
                span = where.get(r["symbol"])
                if not span:
                    continue
                part = (
                    cols[n][span[0] : span[1] + 1]
                    for n in ("minute_et", "high", "low", "close", "volume")
                )
                result = trade(*part, r["official"])
                if result:
                    found.append({"day": day, "symbol": r["symbol"], "mcap": r["mcap"], "adv": r["adv"],
                                  "move": r["move"], **result})  # fmt: skip
        pq.write_table(pa.Table.from_pylist(found), target)
        print(f"{year}: {len(found)} trades", flush=True)


def load() -> dict[str, np.ndarray]:
    out = folder()
    allowance = """(case when coalesce(adv, 0) < 1e6 then 0.0025 when adv < 1e7 then 0.0010
                         when adv < 1e8 then 0.0005 else 0.0002 end)"""
    fee = "least(0.01, greatest(0.000175, 0.0035 / entry))"
    nets = ", ".join(
        f"{x} - 2 * {fee} - (case when {x}_auction then {allowance} else 0 end) as {x}"
        for x in EXITS
    )
    hows = ", ".join(f"{x}_how" for x in DIPS)
    table = duckdb.sql(
        f"""select day, symbol, year(day) as yr, (date_diff('day', DATE '2003-12-29', day) // 7) as week,
                   move, mcap, entry, entry_dollars, pre_dollars, {nets}, {hows}
            from read_parquet('{out}/trades_*.parquet') order by day, symbol"""
    ).to_arrow_table()
    return {n: table.column(n).to_numpy(zero_copy_only=False) for n in table.column_names}


def pick(d: dict, move: str, size: str, period: str) -> np.ndarray:
    lo, hi = MOVES[move]
    small, big = SIZES[size]
    first, last = PERIODS[period]
    return ((d["move"] >= lo) & (d["move"] < hi) & (d["mcap"] >= small) & (d["mcap"] < big)
            & (d["yr"] >= first) & (d["yr"] <= last))  # fmt: skip


def measure(d: dict, keep: np.ndarray, exit_: str) -> dict:
    n = int(keep.sum())
    if n < 3:
        return {"n": n}
    net = d[exit_][keep].astype(float)
    _, t, _ = weekly(net, d["week"][keep])
    years = d["yr"][keep]
    positive = sum(net[years == y].mean() > 0 for y in set(years))
    return {"n": n, "net": net.mean(), "median": np.median(net), "t": t, "pos": positive,
            "years": len(set(years)), "wins": (net > 0).mean(), "worst": net.min(),
            "worst1": np.sort(net)[: max(1, n // 100)].mean(),
            "minute": np.median(d["entry_dollars"][keep])}  # fmt: skip


def show(label: str, m: dict) -> str:
    if m["n"] < 3:
        return f"{label:28} {m['n']:>5}"
    return (f"{label:28} {m['n']:>5}  net {100 * m['net']:>6.2f}%  median {100 * m['median']:>6.2f}%  "
            f"t {m['t']:>5.2f}  yrs {m['pos']} of {m['years']}  wins {100 * m['wins']:>3.0f}%  "
            f"worst {100 * m['worst']:>6.0f}%  worst 1% {100 * m['worst1']:>6.0f}%  "
            f"entry minute ${m['minute']:>9,.0f}")  # fmt: skip


def meets(m: dict, bar: str) -> bool:
    trades, net, t, years = BAR[bar]
    return m["n"] >= trades and m["net"] >= net and m["t"] >= t and m["pos"] >= years


def search() -> None:
    d = load()
    print(f"{len(d['day'])} shorts at 09:28, 2005 to 2023. Search years 2010 to 2017.")
    passed = []
    for move in MOVES:
        for size in SIZES:
            keep = pick(d, move, size, "search")
            for exit_ in EXITS:
                m = measure(d, keep, exit_)
                label = f"{move} {size} {exit_}"
                print(show(label, m))
                if meets(m, "search"):
                    passed.append(label)
    print("\nMeet the search bar:", passed or "none")


def test(move: str, size: str, exit_: str, periods: tuple[str, ...] = ("early", "late")) -> None:
    d = load()
    for period in periods:
        keep = pick(d, move, size, period)
        m = measure(d, keep, exit_)
        verdict = "too thin" if m["n"] < BAR["test"][0] else "pass" if meets(m, "test") else "fail"
        print(show(f"{move} {size} {exit_} {period}", m), verdict)
        for year in sorted(set(d["yr"][keep])):
            mine = keep & (d["yr"] == year)
            print(
                f"    {year}: {mine.sum():>5}  {100 * d[exit_][mine].astype(float).mean():>6.2f}%"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("scan", "collect", "search", "test", "check"))
    parser.add_argument("rest", nargs="*")
    parser.add_argument("--budget", type=float, default=150.0)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if args.command == "scan":
        scan(args.budget, args.workers)
    elif args.command == "collect":
        collect(int(args.rest[0]), int(args.rest[1]), redo="redo" in args.rest)
    elif args.command == "search":
        search()
    elif args.command == "test":
        test(*args.rest[:3])
    else:
        test(*args.rest[:3], periods=("check",))


if __name__ == "__main__":
    main()
