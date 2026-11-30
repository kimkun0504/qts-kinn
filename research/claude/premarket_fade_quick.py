"""strategies/premarket_fade/HYPOTHESIS.md, addendum of 2026-11-30 17:32 ET: the same short at
09:28, bought back within ten minutes.

    cd research/claude
    uv run python premarket_fade_quick.py collect 2005 2023
    uv run python premarket_fade_quick.py search
    uv run python premarket_fade_quick.py test up50 small m935
    uv run python premarket_fade_quick.py check up50 small m935
    uv run python premarket_fade_quick.py describe
"""

from __future__ import annotations

import sys
from collections import defaultdict

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from premarket_fade import BAR, CLOSE, MOVES, OPEN, READ, SIZES, folder, measure, meets, pick, show

from kinn.core.settings import load_settings
from kinn.data.store import DataStore

LAST = 578
TIMES = {"m931": 571, "m935": 575, "m938": LAST}
DIPS = {"dip3": 0.03, "dip5": 0.05, "dip10": 0.10}
EXITS = ("open", *TIMES, *DIPS)


def trade(
    minute: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    price: np.ndarray,
    volume: np.ndarray,
    opened: float,
    official: float,
) -> dict | None:
    at = np.flatnonzero((minute >= READ) & (minute < OPEN))
    if not len(at) or at[0] == 0:
        return None
    e = int(at[0])
    entry = float(low[e])
    if entry <= 0:
        return None
    place = np.arange(len(minute))
    row = {"entry": entry, "entry_dollars": float(price[e] * volume[e]),
           "open": 1 - opened / entry, "open_auction": True}  # fmt: skip
    for name, t in TIMES.items():
        later = np.flatnonzero((place > e) & (minute >= t) & (minute < CLOSE))
        row[name] = 1 - (float(high[later[0]]) if len(later) else official) / entry
        row[f"{name}_auction"] = not len(later)
        row[f"{name}_last"] = 1 - (float(price[later[0]]) if len(later) else official) / entry
    window = np.flatnonzero((place > e) & (minute < LAST))
    deepest = float(low[window].min()) if len(window) else entry
    row["deepest"] = 1 - deepest / entry
    for name, dip in DIPS.items():
        filled = deepest < entry * (1 - dip)
        row[name] = dip if filled else row["m938"]
        row[f"{name}_auction"] = not filled and row["m938_auction"]
        row[f"{name}_filled"] = filled
    return row


def collect(first: int, last: int, redo: bool = False) -> None:
    store = DataStore(load_settings())
    out = folder()
    signals = (
        duckdb.sql(
            f"""select s.*, p.open as opened
                from read_parquet('{out}/signals/*.parquet') s
                join read_parquet('{store.root}/panel/*.parquet') p
                  on p.date = s.day and p.symbol = s.symbol
                where p.open > 0 and year(s.day) between {first} and {last}
                order by s.day, s.symbol"""
        )
        .to_arrow_table()
        .to_pylist()
    )
    by_day = defaultdict(list)
    for row in signals:
        by_day[row["day"]].append(row)
    names = ("minute_et", "high", "low", "close", "volume")
    for year in range(first, last + 1):
        target = out / f"quick_{year}.parquet"
        if target.exists() and not redo:
            continue
        found = []
        for day in sorted(d for d in by_day if d.year == year):
            rows = by_day[day]
            bars = store.minute(
                day, symbols=[r["symbol"] for r in rows], columns="symbol, " + ", ".join(names)
            )
            symbol = bars.column("symbol").to_pylist()
            cols = {n: bars.column(n).to_numpy(zero_copy_only=False).astype(float) for n in names}
            where: dict = {}
            for i, s in enumerate(symbol):
                where.setdefault(s, [i, i])[1] = i
            for r in rows:
                span = where.get(r["symbol"])
                if not span:
                    continue
                part = (cols[n][span[0] : span[1] + 1] for n in names)
                result = trade(*part, r["opened"], r["official"])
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
    extra = ", ".join([f"{x}_filled" for x in DIPS] + [f"{x}_last" for x in TIMES])
    table = duckdb.sql(
        f"""select day, symbol, year(day) as yr, (date_diff('day', DATE '2003-12-29', day) // 7) as week,
                   move, mcap, entry, entry_dollars, deepest, {nets}, {extra}
            from read_parquet('{out}/quick_*.parquet') order by day, symbol"""
    ).to_arrow_table()
    return {n: table.column(n).to_numpy(zero_copy_only=False) for n in table.column_names}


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


def describe() -> None:
    d = load()
    print(
        "search years: the deepest price by 09:38 under the short price; orders filled; the 09:35 high against its last trade"
    )
    for move in MOVES:
        for size in SIZES:
            keep = pick(d, move, size, "search")
            deep = d["deepest"][keep].astype(float)
            fills = "  ".join(f"{x} {100 * d[f'{x}_filled'][keep].mean():.0f}%" for x in DIPS)
            gap = (d["m935_last"][keep].astype(float) - d["m935"][keep].astype(float)).mean()
            print(f"{move} {size:7} {int(keep.sum()):>4}  deepest mean {100 * deep.mean():.1f}% median "
                  f"{100 * np.median(deep):.1f}%  filled: {fills}  09:35 high over last {100 * gap:.2f}%")  # fmt: skip


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "collect":
        collect(int(sys.argv[2]), int(sys.argv[3]), redo="redo" in sys.argv)
    elif command == "search":
        search()
    elif command == "describe":
        describe()
    elif command == "test":
        test(*sys.argv[2:5])
    else:
        test(*sys.argv[2:5], periods=("check",))
