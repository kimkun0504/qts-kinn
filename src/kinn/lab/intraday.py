"""Rules read and traded inside one day, from the minute bars (decision 0023, addition 16).

An intraday rule names a read time (say 09:28). Its ``signal(data)`` sees, for every stock and
session, the trades before that minute (``data.price``, ``data.move``, ``data.dollars_so_far``
and the rest of :data:`FIELDS`) and yesterday's daily figures. Where it returns True the Lab
opens a position in the first minute the stock trades at or after the read time, and closes it
the same day: at a target, at a stop, or at the exit time.

- **Snapshots.** The trades before the read time are summed once a month of bars and kept in
  the Lab's cache (``cache/intraday/<bars>/t<minute>/<month>.parquet``), so only the first run
  at a new read time reads the minute bars.
- **Fills.** ``worst``: the opening order gets the worst price of its minute (the low for a
  short, the high for a purchase), and so do a stop and a timed exit. ``last``: the minute's
  last trade, with the cost model's half-spread added. A target is a resting order: it fills
  at its own price only when a later minute trades through it. A minute that reaches the stop
  and the target counts as the stop.
- **No overnight.** Every position is closed by the closing auction of its own session, so a
  short pays no borrow fee here. Whether its shares could be borrowed is not checked.
"""

from __future__ import annotations

import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from kinn.data.seal import HOLDOUT_START
from kinn.lab.engine import AT_CLOSE, AT_OPEN, STOP, TARGET, TIME, Costs, Trade
from kinn.lab.settings import CLOSE_MINUTE, OPEN_MINUTE, Settings, clock_of

KNOWN = "at the read time"
FIELDS: dict[str, tuple[str, str]] = {
    "price": ("The last trade before the read time, as traded that day", KNOWN),
    "move": ("price ÷ the previous close − 1 (0.2 = up 20% on yesterday's close)", KNOWN),
    "since_open": (
        "price ÷ the day's first regular trade − 1; empty before 09:30 or if it has not opened",
        KNOWN,
    ),
    "high_so_far": ("The highest trade from 04:00 to the read time", KNOWN),
    "low_so_far": ("The lowest trade from 04:00 to the read time", KNOWN),
    "volume_so_far": ("Shares traded from 04:00 to the read time", KNOWN),
    "dollars_so_far": ("Dollars traded from 04:00 to the read time", KNOWN),
    "trades_so_far": ("Number of trades from 04:00 to the read time", KNOWN),
    "prev_close": ("The previous session's close, in today's share units", "before the open"),
}
SNAPSHOT_COLUMNS = ("price", "high", "low", "volume", "dollars", "trades", "opened")
WARM_UP_DAYS = 45  # calendar days of snapshots before the period, for the code's own averages
KEEP_TIMES = 6  # read times kept in the cache; the least recently used go first
MAX_BARS = 30_000_000  # minute bars held for one run's signals
MAX_WORKERS = 4


class IntradayError(ValueError):
    """The minute bars cannot serve the run as asked, with a message for the page."""


def _months(first: date, last: date) -> list[tuple[str, date, date]]:
    out, day = [], first.replace(day=1)
    while day <= last:
        after = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
        out.append((day.isoformat()[:7], day, after - timedelta(days=1)))
        day = after
    return out


def _snapshot_month(job: dict) -> str:
    """One month's bars before the read time, summed by session and symbol."""
    target = Path(job["target"])
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    files = ", ".join(f"'{f}'" for f in job["files"])
    con = duckdb.connect()
    try:
        con.execute("set threads=1; set memory_limit='700MB'")
        con.execute(
            f"""copy (
                select cast(bar_start as date) as date, symbol,
                       arg_max(close, minute_et) as price, max(high) as high, min(low) as low,
                       sum(volume) as volume, sum(close * volume) as dollars,
                       sum(transactions) as trades,
                       arg_min(open, minute_et) filter (minute_et >= {OPEN_MINUTE}) as opened
                from read_parquet([{files}]) where minute_et < {int(job["minute"])}
                group by 1, 2 order by 1, 2
            ) to '{tmp}' (format parquet, compression zstd)"""
        )
    finally:
        con.close()
    os.replace(tmp, target)
    return job["month"]


def _trim(folder: Path, keep: Path) -> None:
    """Keep the snapshots of the most recently used read times only."""
    times = sorted((p for p in folder.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
    for old in times[: max(len(times) - KEEP_TIMES, 0)]:
        if old != keep:
            shutil.rmtree(old, ignore_errors=True)


def snapshots(store, cache_dir: Path, minute: int, first: date, last: date,
              progress=None) -> list[Path]:  # fmt: skip
    """The monthly snapshot files covering ``first`` to ``last``, made where missing. A month's
    file always covers every session of that month the store may read."""
    folder = cache_dir / "intraday" / str(store.bars_id) / f"t{minute}"
    folder.mkdir(parents=True, exist_ok=True)
    os.utime(folder)
    wanted, jobs = [], []
    for month, start, end in _months(first, last):
        sealed = HOLDOUT_START - timedelta(days=1)
        files = [str(path) for _, path in store.minute_files(start, min(end, sealed))]
        if not files:
            continue
        target = folder / f"{month}.parquet"
        wanted.append(target)
        if not target.exists():
            jobs.append({"month": month, "files": files, "minute": minute,
                         "target": str(target)})  # fmt: skip
    if jobs:
        stage = f"Reading the minute bars before {clock_of(minute)} (kept for the next run)"
        if progress:
            progress(stage, 0.0)
        workers = max(1, min(MAX_WORKERS, (os.cpu_count() or 2) - 1, len(jobs)))
        if workers == 1:
            for done, job in enumerate(jobs, start=1):
                _snapshot_month(job)
                if progress:
                    progress(stage, done / len(jobs))
        else:
            with ThreadPoolExecutor(workers) as pool:  # DuckDB works outside the GIL
                futures = [pool.submit(_snapshot_month, job) for job in jobs]
                for done, future in enumerate(as_completed(futures), start=1):
                    future.result()
                    if progress:
                        progress(stage, done / len(jobs))
        _trim(folder.parent, folder)
    return wanted


def read_snapshots(paths: list[Path], first: date, last: date) -> pa.Table:
    if not paths:
        return pa.table({"date": pa.array([], pa.date32()), "symbol": pa.array([], pa.string()),
                         **{c: pa.array([], pa.float64()) for c in SNAPSHOT_COLUMNS}})  # fmt: skip
    table = pq.read_table([str(p) for p in paths])
    days = table["date"].to_numpy(zero_copy_only=False).astype("datetime64[D]")
    keep = (days >= np.datetime64(first)) & (days <= np.datetime64(last))
    table = table.filter(pa.array(keep))
    return table.set_column(table.schema.get_field_index("date"), "date",
                            table["date"].cast(pa.date32()))  # fmt: skip


@dataclass
class Bars:
    """One signal's minute bars, from its entry minute to the minute it must be out by."""

    row: int
    stock: int
    minute: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray


def load_bars(store, sessions: np.ndarray, cells: np.ndarray, symbols: list[str],
              settings: Settings, progress=None) -> list[Bars]:  # fmt: skip
    """The bars each signal needs. ``cells`` is rows of (session row, stock column), ordered by
    row; ``symbols`` is the symbol each traded under that day. A signal whose stock does not
    trade within ``enter_within`` minutes of the read time gets no bars and no trade."""
    day = settings.intraday
    read, leave = day.read_minute, day.exit_minute
    found: list[Bars] = []
    if not len(cells):
        return found
    first = sessions[cells[0, 0]].astype(object)
    last = sessions[cells[-1, 0]].astype(object)
    files = dict(store.minute_files(first, last))
    con = duckdb.connect()
    held = 0
    try:
        con.execute("set threads=2; set memory_limit='1GB'")
        rows, starts = np.unique(cells[:, 0], return_index=True)
        ends = [*starts[1:], len(cells)]
        for k, (row, start, end) in enumerate(zip(rows, starts, ends, strict=True)):
            if progress and k % 20 == 0:
                progress(k / len(rows))
            path = files.get(sessions[row].astype(object))
            if path is None:
                continue
            wanted = {symbols[i]: int(cells[i, 1]) for i in range(start, end) if symbols[i]}
            if not wanted:
                continue
            table = con.sql(
                f"""select symbol, minute_et, open, high, low, close from read_parquet('{path}')
                    where symbol in (select unnest(?)) and minute_et >= ? and minute_et < ?
                    order by symbol, minute_et""",
                params=[list(wanted), read, CLOSE_MINUTE],
            ).to_arrow_table()
            if not table.num_rows:
                continue
            names = table["symbol"].to_pylist()
            minute = table["minute_et"].to_numpy(zero_copy_only=False).astype(np.int16)
            cols = [table[c].to_numpy(zero_copy_only=False).astype(np.float32)
                    for c in ("open", "high", "low", "close")]  # fmt: skip
            bounds = [0, *[i for i in range(1, len(names)) if names[i] != names[i - 1]], len(names)]
            for lo, hi in zip(bounds[:-1], bounds[1:], strict=True):
                m = minute[lo:hi]
                if m[0] >= read + day.enter_within:
                    continue
                after = np.flatnonzero(m >= leave)
                cut = lo + (int(after[0]) + 1 if after.size else len(m))
                found.append(Bars(int(row), wanted[names[lo]], minute[lo:cut].copy(),
                                  *(c[lo:cut].copy() for c in cols)))  # fmt: skip
                held += cut - lo
            if held > MAX_BARS:
                raise IntradayError(
                    f"This rule signals too often to follow minute by minute ({len(cells):,} "
                    "signals). Tighten the rule, shorten the period or exit earlier in the day."
                )
    finally:
        con.close()
    return found


def trade(bars: Bars, settings: Settings, costs: Costs, *, opened: float, closed: float,
          adv: float, priority: float) -> Trade | None:  # fmt: skip
    """The trade one signal makes, or None when the stock gives no usable price."""
    day = settings.intraday
    short = settings.entry.side == "short"
    worst = day.fill == "worst"
    leave = day.exit_minute
    taken = bars.open if day.fill == "open" else bars.close  # the fill when not the worst price
    entry = float((bars.low if short else bars.high)[0] if worst else taken[0])
    if not entry > 0:
        return None
    sign = -1.0 if short else 1.0
    stop, target = settings.exit.stop_loss, settings.exit.take_profit
    minute = bars.minute[1:]
    inside = minute < leave
    adverse = (bars.high if short else bars.low)[1:][inside]
    favourable = (bars.low if short else bars.high)[1:][inside]
    stop_hit = np.zeros(adverse.shape, dtype=bool)
    target_hit = np.zeros(adverse.shape, dtype=bool)
    if stop:
        level = entry * (1 - sign * stop)
        stop_hit = adverse >= level if short else adverse <= level
    if target:
        goal = entry * (1 + sign * target)
        target_hit = favourable < goal if short else favourable > goal
    hit = stop_hit | target_hit
    passive = auction = False
    if hit.any():
        i = int(np.argmax(hit))
        exit_minute = int(minute[inside][i])
        if stop_hit[i]:
            opening = float(bars.open[1:][inside][i])
            beyond = max(level, opening) if short else min(level, opening)
            price, reason = (float(adverse[i]) if worst else beyond), STOP
        else:
            price, reason, passive = goal, TARGET, True
    elif day.exit_at == "open":
        price, reason, auction, exit_minute = opened, AT_OPEN, True, OPEN_MINUTE
    else:
        at = np.flatnonzero(minute >= leave)
        if day.exit_at != "close" and at.size:
            j = int(at[0]) + 1
            against = float((bars.high if short else bars.low)[j])
            price, reason = (against if worst else float(taken[j])), TIME
            exit_minute = int(bars.minute[j])
        else:
            price, reason, auction, exit_minute = closed, AT_CLOSE, True, CLOSE_MINUTE
    if not price > 0:
        return None
    shares = max(int(settings.book.position_size // entry), 1)
    value = shares * entry
    move = price / entry - 1
    gross = -move if short else move
    opening_side, closing_side = ("sell", "buy") if short else ("buy", "sell")
    fee_in, slip_in = costs.side(side=opening_side, price=entry, value=value, adv=adv,
                                 auction=False, slippage=not worst)  # fmt: skip
    fee_out, slip_out = costs.side(side=closing_side, price=price, adv=adv, auction=auction,
                                   value=max(value * (1 + move), 0.01), passive=passive,
                                   slippage=not worst)  # fmt: skip
    cost = fee_in + slip_in + fee_out + slip_out
    return Trade(bars.stock, bars.row, bars.row, bars.row, reason, entry, float(price), shares,
                 value, gross, gross - cost / value, gross - (cost + slip_in + slip_out) / value,
                 fee_in + slip_in, fee_out + slip_out, 0.0, priority, short, 0.0,
                 int(bars.minute[0]), exit_minute)  # fmt: skip


def simulate(bars: list[Bars], settings: Settings, costs: Costs, *, opened: np.ndarray,
             closed: np.ndarray, adv: np.ndarray, priority: np.ndarray) -> list[Trade]:  # fmt: skip
    """Every trade the loaded signals make under ``settings`` (one a stock a session)."""
    trades = []
    for b in bars:
        cell = (b.row, b.stock)
        normal = float(adv[cell]) if np.isfinite(adv[cell]) else float("nan")
        first = float(priority[cell]) if np.isfinite(priority[cell]) else 0.0
        made = trade(b, settings, costs, opened=float(opened[cell]), closed=float(closed[cell]),
                     adv=normal, priority=first)  # fmt: skip
        if made is not None:
            trades.append(made)
    trades.sort(key=lambda t: (t.entry_row, -t.priority, t.stock))
    return trades
