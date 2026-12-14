"""Shared inputs for the round 2 intraday plans (strategies/eod_reversal, gap_reversal_open,
daytime_anomaly; all pre-registered in commit f59f7cc before this ran).

    cd research/claude
    uv run python round2_data.py news       # 8-K acceptance windows per stock and session
    uv run python round2_data.py collect    # one row per stock and session: the minute prices

`collect` writes snap/YYYY-MM.parquet: for each common stock at $3+ and $5M+ a day, the prices
each plan reads (09:25 premarket, the 09:30, 09:35 and 09:45 minutes, 15:00, the 15:30 minute,
the closing range). It computes no returns. Reads nothing on or after the holdout start.
"""

from __future__ import annotations

import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import sec_times

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.data.store import DataStore

START, END = date(2003, 9, 10), date(2023, 11, 8)
assert END < HOLDOUT_START
DAY = re.compile(r"(\d{4}-\d{2}-\d{2})\.parquet$")
PATTERN = r"(\d{4}-\d{2}-\d{2})\.parquet$"


def folder() -> Path:
    out = load_settings().data_dir / "research" / "intraday_round2"
    (out / "snap").mkdir(parents=True, exist_ok=True)
    return out


def news() -> None:
    """news.parquet: (permaticker, day, before_0925, before_1500) for every 8-K of any item.
    ``day`` is the first session whose 16:00 close comes after the acceptance."""
    stocks, days = sec_times.numbers(), sec_times.sessions()
    rows: set[tuple[int, date, bool, bool]] = set()
    for row in sec_times.filings("8k.jsonl.gz"):
        if row["form"] != "8-K" or row["cik"] not in stocks:
            continue
        when = sec_times.accepted(row)
        if when is None:
            continue
        d = sec_times.reaction_session(days, when)
        if d is None or d > END:
            continue
        before_0925 = when[0] < d or when[1] < 565
        before_1500 = when[0] < d or when[1] < 900
        for permaticker in stocks[row["cik"]]:
            rows.add((permaticker, d, before_0925, before_1500))
    keys = sorted(rows)
    table = pa.table({
        "permaticker": [k[0] for k in keys], "day": [k[1] for k in keys],
        "before_0925": [k[2] for k in keys], "before_1500": [k[3] for k in keys],
    })  # fmt: skip
    pq.write_table(table, folder() / "news.parquet")
    print(f"{table.num_rows} 8-K rows")


FIELDS = """
    arg_max(close, minute_et) filter (where minute_et between 870 and 899) as p1500,
    max(minute_et) filter (where minute_et between 870 and 899) as m1500,
    arg_min(open, minute_et) filter (where minute_et between 930 and 934) as o1530,
    arg_min(high, minute_et) filter (where minute_et between 930 and 934) as h1530,
    arg_min(low, minute_et) filter (where minute_et between 930 and 934) as l1530,
    arg_max(close, minute_et) filter (where minute_et between 570 and 959) as c1559,
    min(low) filter (where minute_et between 959 and 965) as lo_close,
    max(high) filter (where minute_et between 959 and 965) as hi_close,
    arg_max(close, minute_et) filter (where minute_et between 240 and 564) as pre_last,
    max(minute_et) filter (where minute_et between 240 and 564) as pre_minute,
    min(low) filter (where minute_et between 240 and 564) as pre_low,
    count(*) filter (where minute_et between 240 and 564) as pre_bars,
    arg_min(open, minute_et) filter (where minute_et between 570 and 574) as o0930,
    arg_min(high, minute_et) filter (where minute_et between 570 and 574) as h0930,
    arg_min(low, minute_et) filter (where minute_et between 570 and 574) as l0930,
    arg_min(open, minute_et) filter (where minute_et between 575 and 579) as o0935,
    arg_min(open, minute_et) filter (where minute_et between 585 and 589) as o0945
"""


def collect() -> None:
    store = DataStore(load_settings())
    out = folder() / "snap"
    con = duckdb.connect()
    scratch = tempfile.mkdtemp()
    con.execute(f"set threads=10; set memory_limit='16GB'; set temp_directory='{scratch}'")
    months = sorted({(d.year, d.month) for d in store.sessions(START, END)})
    for y, m in months:
        target = out / f"{y}-{m:02d}.parquet"
        if target.exists():
            continue
        year_dir = store.bars_root / "minute" / f"year={y}"
        files = sorted(str(p) for p in year_dir.glob(f"{y}-{m:02d}-*.parquet"))
        files = [f for f in files if START <= date.fromisoformat(DAY.search(f).group(1)) <= END]
        if not files:
            continue
        t0 = time.time()
        con.execute(
            f"""create or replace table u as
                select date as day, symbol from read_parquet('{store.root}/panel/year={y}.parquet')
                where month(date) = {m} and date between DATE '{START}' and DATE '{END}'
                  and category like '%Common Stock%' and prev_close >= 3 and adv20_prev >= 5e6"""
        )
        listed = ", ".join(f"'{f}'" for f in files)
        tmp = target.with_suffix(".tmp")
        con.execute(
            f"""copy (
                with b as (
                    select cast(regexp_extract(filename, '{PATTERN}', 1) as date) as day,
                           symbol, minute_et, open, high, low, close
                    from read_parquet([{listed}], filename=true)
                    where minute_et between 240 and 589 or minute_et between 870 and 965)
                select day, symbol, {FIELDS}
                from b semi join u using (day, symbol)
                group by day, symbol order by day, symbol)
                to '{tmp}' (format parquet, compression zstd)"""
        )
        tmp.rename(target)
        n = con.execute(f"select count(*) from '{target}'").fetchone()[0]
        print(f"{y}-{m:02d}: {len(files)} days, {n} rows, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    {"news": news, "collect": collect}[sys.argv[1]]()
