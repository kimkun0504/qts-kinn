"""Rules that trade on every minute (decision 0023, addition 18).

A minute rule is a function ``minute_signal(day)`` instead of ``signal(data)``. The Lab calls
it once a session with that session's one-minute bars from 04:00 to the end of the trading
window, for the stocks in the universe that morning, and gets back two tables of True/False
(minutes × stocks): where to get in and where to get out. A stock can be traded many times
a day; every position is closed by the end of the window.

- **Bars.** ``day.close`` is carried forward through minutes without a trade (empty until
  the stock's first trade of the day); ``day.open``, ``day.high`` and ``day.low`` are empty
  in such minutes, ``day.volume`` is 0 and ``day.traded`` is False.
- **Orders.** A True on a minute's row is acted on in the next minute the stock trades: a
  way in only within ``enter_within`` minutes, a way out whenever it next trades. Signals
  count from ``read_at``; no new position is opened when its fill could fall past
  ``exit_at``, and at ``exit_at`` everything is closed at the next trade.
- **Fills.** ``open``: the first trade of the fill minute plus the half-spread; ``last``: its
  last trade plus the half-spread; ``worst``: its worst price (the high for a purchase, the
  low for a sale) and no spread.
- **Lookahead.** On a few sessions the rule is run again on the bars cut off at mid-window;
  its answers up to the cut must not change.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from kinn.costs.model import CostModel
from kinn.lab.engine import AT_CLOSE, EXIT_SIGNAL, REASONS, STOP, TARGET, TIME
from kinn.lab.settings import CLOSE_MINUTE, FIRST_MINUTE, Settings

GRACE = 30  # minutes after the window in which a position still open may find its last trade
MAX_TRADES = 6_000_000
AHEAD = 6  # sessions read ahead of the one being worked on
CHECKED_DAYS = 6
FIELDS: dict[str, str] = {
    "close": "The minute's last trade, carried forward through minutes without one",
    "open": "The minute's first trade (empty when nothing traded)",
    "high": "The minute's highest trade (empty when nothing traded)",
    "low": "The minute's lowest trade (empty when nothing traded)",
    "volume": "Shares traded in the minute (0 when nothing traded)",
    "traded": "True where the stock traded in the minute",
    "prev_close": "The previous session's close, in today's share units (one value a stock)",
    "minutes": "The minutes of the day on the rows: 240 is 04:00, 570 is 09:30",
    "date": "The session's date",
    "params": "The numbers in SETTINGS['params'], as the settings panel has them",
}


class MinuteError(ValueError):
    """The rule or its settings cannot be run minute by minute, with a message for the page."""


@dataclass
class DayBars:
    """One session's bars as arrays, minutes × stocks, from 04:00."""

    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    traded: np.ndarray


class Day:
    """What ``minute_signal`` sees: one session's bars up to the end of the window."""

    def __init__(self, when: date, bars: DayBars, rows: int, stocks: pd.Index,
                 prev_close: np.ndarray, params: dict[str, float]) -> None:  # fmt: skip
        self.date = when
        self.params = dict(params)
        self.minutes = pd.Index(np.arange(FIRST_MINUTE, FIRST_MINUTE + rows), name="minute")
        self.stocks = stocks
        self.prev_close = pd.Series(prev_close, index=stocks, name="prev_close")
        self._bars, self._rows = bars, rows
        self._frames: dict[str, pd.DataFrame] = {}

    def __getattr__(self, name: str) -> pd.DataFrame:
        if name.startswith("_") or name not in ("open", "high", "low", "close", "volume", "traded"):
            raise AttributeError(f"day has no field '{name}'. It has: {', '.join(FIELDS)}.")
        if name not in self._frames:
            values = getattr(self._bars, name)[: self._rows]
            self._frames[name] = pd.DataFrame(values, index=self.minutes, columns=self.stocks,
                                              copy=False)  # fmt: skip
        return self._frames[name].copy(deep=False)

    def cut(self, rows: int) -> Day:
        return Day(
            self.date, self._bars, rows, self.stocks, self.prev_close.to_numpy(), self.params
        )


def read_day(path: Path, symbols: list[str], rows: int) -> DayBars:
    """The bars of ``symbols`` (one column each, in order) for the first ``rows`` minutes
    from 04:00."""
    con = duckdb.connect()
    try:
        con.execute("set threads=1")
        table = con.sql(
            f"""select symbol, minute_et, open, high, low, close, volume
                from read_parquet('{path}')
                where symbol in (select unnest(?)) and minute_et >= ? and minute_et < ?""",
            params=[symbols, FIRST_MINUTE, FIRST_MINUTE + rows],
        ).to_arrow_table()
    finally:
        con.close()
    shape = (rows, len(symbols))
    grid = {
        name: np.full(shape, np.nan, dtype=np.float32) for name in ("open", "high", "low", "close")
    }
    volume = np.zeros(shape, dtype=np.float32)
    traded = np.zeros(shape, dtype=bool)
    if table.num_rows:
        order = np.argsort(np.array(symbols, dtype=object), kind="stable")
        names = np.array(symbols, dtype=object)[order]
        found = np.searchsorted(names, table["symbol"].to_numpy(zero_copy_only=False))
        cols = order[found]
        at = table["minute_et"].to_numpy(zero_copy_only=False).astype(np.int64) - FIRST_MINUTE
        for name in grid:
            grid[name][at, cols] = table[name].to_numpy(zero_copy_only=False)
        volume[at, cols] = table["volume"].to_numpy(zero_copy_only=False)
        traded[at, cols] = True
    close = grid["close"]
    last = np.where(traded, np.arange(rows)[:, None], -1)
    np.maximum.accumulate(last, axis=0, out=last)
    filled = np.where(last >= 0, close[np.maximum(last, 0), np.arange(shape[1])[None, :]], np.nan)
    return DayBars(
        grid["open"], grid["high"], grid["low"], filled.astype(np.float32), volume, traded
    )


def _table(out, day: Day, name: str) -> np.ndarray:
    shape = (len(day.minutes), len(day.stocks))
    if isinstance(out, pd.DataFrame):
        if out.shape != shape:
            out = out.reindex(index=day.minutes, columns=day.stocks)
        out = out.to_numpy()
    if not isinstance(out, np.ndarray) or out.shape != shape:
        raise MinuteError(f"minute_signal(day) must return two tables shaped like day.close "
                          f"(minutes × stocks); the {name} one is not.")  # fmt: skip
    if out.dtype != bool:
        with np.errstate(invalid="ignore"):
            numbers = out.astype(np.float64)
        out = np.isfinite(numbers) & (numbers != 0)
    return out


def signals(function: Callable, day: Day) -> tuple[np.ndarray, np.ndarray]:
    """(get in, get out) from the owner's function, as boolean arrays."""
    out = function(day)
    if not isinstance(out, tuple) or len(out) != 2:
        raise MinuteError("minute_signal(day) must return two tables: where to get in and "
                          "where to get out (return enter, leave).")  # fmt: skip
    return _table(out[0], day, "first"), _table(out[1], day, "second")


@dataclass
class DayTrades:
    stock: np.ndarray
    entry_minute: np.ndarray
    exit_minute: np.ndarray
    entry_price: np.ndarray
    exit_price: np.ndarray
    reason: np.ndarray
    passive: np.ndarray
    signals: int
    peak: int


def simulate_day(bars: DayBars, enter: np.ndarray, leave: np.ndarray, settings: Settings,
                 closed: np.ndarray, priority: np.ndarray | None = None) -> DayTrades:  # fmt: skip
    """Every round trip of one session. ``closed`` is each stock's official close, for a
    position that finds no trade after the window."""
    day = settings.intraday
    short = settings.entry.side == "short"
    start, end = day.read_minute - FIRST_MINUTE, day.exit_minute - FIRST_MINUTE
    last_new = end - day.enter_within
    rows, stocks = bars.close.shape
    stop, target = settings.exit.stop_loss, settings.exit.take_profit
    cap = settings.book.max_positions
    sign = -1.0 if short else 1.0
    opening = {"open": bars.open, "last": bars.close, "worst": bars.low if short else bars.high}[
        day.fill
    ]
    closing = {"open": bars.open, "last": bars.close, "worst": bars.high if short else bars.low}[
        day.fill
    ]
    adverse, favourable = (bars.high, bars.low) if short else (bars.low, bars.high)
    held = np.zeros(stocks, dtype=bool)
    wait_in = np.zeros(stocks, dtype=np.int16)
    wait_out = np.zeros(stocks, dtype=bool)
    timed = np.zeros(stocks, dtype=bool)
    paid = np.zeros(stocks, dtype=np.float64)
    since = np.zeros(stocks, dtype=np.int32)
    found: list[tuple] = []
    asked = peak = 0

    def close_out(which: np.ndarray, t: int, price: np.ndarray, reason: int, resting: bool) -> None:
        index = np.flatnonzero(which)
        if not index.size:
            return
        found.append((index, since[index].copy(), np.full(index.size, t), paid[index].copy(),
                      np.asarray(price, dtype=np.float64)[index] if np.ndim(price) else
                      np.full(index.size, float(price)), np.full(index.size, reason),
                      np.full(index.size, resting)))  # fmt: skip
        held[index] = False
        wait_out[index] = False
        timed[index] = False

    for t in range(start, rows):
        trades = bars.traded[t]
        if t >= end:
            timed |= held & ~wait_out
            wait_out |= held
        if held.any():
            leaving = held & wait_out & trades
            at_the_end, on_a_signal = leaving & timed, leaving & ~timed
            close_out(at_the_end, t, closing[t], TIME, False)
            close_out(on_a_signal, t, closing[t], EXIT_SIGNAL, False)
            earlier = held & trades & (since < t)
            if stop and earlier.any():
                level = paid * (1 - sign * stop)
                with np.errstate(invalid="ignore"):
                    hit = earlier & ((adverse[t] >= level) if short else (adverse[t] <= level))
                    beyond = (
                        np.maximum(level, bars.open[t])
                        if short
                        else np.minimum(level, bars.open[t])
                    )
                close_out(hit, t, adverse[t] if day.fill == "worst" else beyond, STOP, False)
                earlier &= held
            if target and earlier.any():
                goal = paid * (1 + sign * target)
                with np.errstate(invalid="ignore"):
                    hit = earlier & ((favourable[t] < goal) if short else (favourable[t] > goal))
                close_out(hit, t, goal, TARGET, True)
        if t < end:
            buying = (wait_in > 0) & trades & ~held
            if cap and buying.any():
                room = cap - int(held.sum())
                index = np.flatnonzero(buying)
                if index.size > max(room, 0):
                    rank = priority[index] if priority is not None else -index.astype(float)
                    keep = index[np.argsort(-np.nan_to_num(rank), kind="stable")[: max(room, 0)]]
                    buying = np.zeros(stocks, dtype=bool)
                    buying[keep] = True
                    wait_in[index] = 0
            if buying.any():
                price = opening[t]
                ok = buying & (price > 0)
                held |= ok
                paid[ok] = price[ok]
                since[ok] = t
                wait_in[buying] = 0
                peak = max(peak, int(held.sum()))
            wait_in[wait_in > 0] -= 1
            if t < last_new:
                new = enter[t] & ~held & (wait_in == 0)
                asked += int(new.sum())
                wait_in[new] = day.enter_within
            wait_out |= leave[t] & held
        elif not held.any():
            break
    if held.any():
        price = np.where(closed > 0, closed, paid)
        close_out(held.copy(), CLOSE_MINUTE - FIRST_MINUTE, price, AT_CLOSE, False)
    if not found:
        empty = np.array([], dtype=np.int64)
        return DayTrades(empty, empty, empty, empty.astype(float), empty.astype(float), empty,
                         empty.astype(bool), asked, peak)  # fmt: skip
    cols = [np.concatenate(parts) for parts in zip(*found, strict=True)]
    return DayTrades(cols[0], cols[1] + FIRST_MINUTE, cols[2] + FIRST_MINUTE, cols[3], cols[4],
                     cols[5], cols[6], asked, peak)  # fmt: skip


def order_costs(
    model: CostModel,
    *,
    sell: bool,
    price: np.ndarray,
    shares: np.ndarray,
    adv: np.ndarray,
    kind: np.ndarray,
    spread: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """(fees and commission, slippage at 1×) for many orders at once: the cost model's own
    arithmetic. ``kind``: 0 an order that takes the price, 1 a resting order filled at its own
    price, 2 an auction. ``spread``: add the half-spread to the orders that take the price."""
    value = price * shares
    raw = np.maximum(shares * model.commission_per_share, model.commission_min)
    commission = np.minimum(raw, value * model.commission_max_fraction)
    remove = np.where(price < 1.0, value * model.exchange_remove_fraction_under_1,
                      shares * model.exchange_remove_per_share)  # fmt: skip
    venue = np.select([kind == 0, kind == 1], [remove, shares * model.exchange_add_per_share],
                      shares * model.auction_per_share)  # fmt: skip
    fees = (venue + shares * (model.clearing_per_share + model.cat_per_share)
            + commission * model.pass_through_fraction)  # fmt: skip
    if sell:
        fees = fees + value * model.sec_fee_fraction + np.minimum(shares * model.taf_per_share,
                                                                  model.taf_max)  # fmt: skip
    bps = np.full(price.shape, model.half_spread_unknown, dtype=np.float64)
    known = np.isfinite(adv)
    for floor, level in reversed(model.half_spread_table):
        bps = np.where(known & (adv >= floor), level, bps)
    bps = np.where(price < 5.0, bps * model.under_5_multiplier, bps)
    bps = np.maximum(bps, 0.5 * model.tick / price * 1e4)
    taking = bps / 1e4 * value if spread else np.zeros(price.shape)
    slippage = np.select([kind == 0, kind == 1], [taking, 0.0], value * model.auction_bps / 1e4)
    return commission + fees, slippage


def ahead(jobs: list, work: Callable, threads: int = 4) -> Iterator:
    """``work(job)`` for each job in order, a few read ahead on other threads."""
    with ThreadPoolExecutor(threads) as pool:
        waiting: deque = deque()
        for job in jobs:
            waiting.append(pool.submit(work, job))
            if len(waiting) >= AHEAD:
                yield waiting.popleft().result()
        while waiting:
            yield waiting.popleft().result()


def reason_names(codes: np.ndarray) -> np.ndarray:
    return np.array(REASONS, dtype=object)[codes]


def run(
    function: Callable,
    data,
    settings: Settings,
    model: CostModel,
    progress: Callable[[float], None] | None = None,
) -> tuple[pd.DataFrame, dict, dict, dict]:
    """Every session of the period through the rule: (the trades, the book by session, the
    lookahead check, counts). ``data`` is the run's :class:`kinn.lab.data.LabData`."""
    day = settings.intraday
    if not day.enabled:
        raise MinuteError("A minute rule trades inside the day: turn on Intraday in the settings "
                          "(or SETTINGS = {'intraday': {'enabled': True, ...}}).")  # fmt: skip
    if day.exit_at == "open":
        raise MinuteError("A minute rule is flat by a time or by the close, not 'open'.")
    if settings.entry.mode != "signal" or settings.entry.side == "both":
        raise MinuteError("A minute rule is long or short, on signals.")
    window = day.exit_minute - FIRST_MINUTE
    rows_all = min(window + GRACE, CLOSE_MINUTE - FIRST_MINUTE)
    first, last = data.first_row, data.last_signal_row + 1
    sessions = data.sessions
    files = dict(data._store.minute_files(sessions[first].astype(object),
                                          sessions[last].astype(object)))  # fmt: skip
    eligible, codes = data.array("eligible"), data.array("symbol_code")
    prev, closed, adv = data.array("prev_close"), data.array("close"), data.array("adv20")
    jobs = []
    for row in range(first, last + 1):
        path = files.get(sessions[row].astype(object))
        cols = np.flatnonzero(eligible[row] & (codes[row] >= 0))
        if path is not None and cols.size:
            jobs.append((row, cols, path, [data.symbol(row, int(c)) for c in cols]))
    step = max(len(jobs) // CHECKED_DAYS, 1)
    checked_rows = {job[0] for job in jobs[step // 2 :: step][:CHECKED_DAYS]}
    look: dict = {"passed": True, "checked": [], "detail": ""}
    parts: list[tuple] = []
    peaks = np.zeros(len(sessions), dtype=np.int32)
    asked = made_so_far = 0
    for k, ((row, cols, _, _), bars) in enumerate(
        ahead(jobs, lambda job: (job, read_day(job[2], job[3], rows_all)))
    ):
        if progress and k % 10 == 0:
            progress(k / len(jobs))
        when = sessions[row].astype(object)
        today = Day(when, bars, window, data.columns[cols], prev[row, cols], settings.params)
        enter, leave = signals(function, today)
        if row in checked_rows and look["passed"]:
            cut = (day.read_minute - FIRST_MINUTE + window) // 2
            again_in, again_out = signals(function, today.cut(cut))
            look["checked"].append(str(when))
            for label, full, part in (("first", enter, again_in), ("second", leave, again_out)):
                same = full[:cut] == part
                if not same.all():
                    r, c = np.argwhere(~same)[0]
                    minute = FIRST_MINUTE + int(r)
                    look.update(passed=False, detail=(
                        f"minute_signal(day) changed when {when} was cut off at "
                        f"{(FIRST_MINUTE + cut) // 60:02d}:{(FIRST_MINUTE + cut) % 60:02d}: its "
                        f"{label} table at {minute // 60:02d}:{minute % 60:02d} for "
                        f"{data.columns[cols[c]]} gave {bool(full[r, c])} with the later minutes "
                        f"and {bool(part[r, c])} without them. The code uses minutes after the "
                        "one it signals on (look for shift(-1), centered windows, or statistics "
                        "over the whole day such as .max() or .mean())."))  # fmt: skip
                    break
        done = simulate_day(bars, enter, leave, settings, closed[row, cols].astype(np.float64),
                            adv[row, cols].astype(np.float64))  # fmt: skip
        asked += done.signals
        peaks[row] = done.peak
        if done.stock.size:
            parts.append((np.full(done.stock.size, row), cols[done.stock], done.entry_minute,
                          done.exit_minute, done.entry_price, done.exit_price, done.reason,
                          done.passive))  # fmt: skip
            made_so_far += done.stock.size
            if made_so_far > MAX_TRADES:
                raise MinuteError(
                    f"This rule trades too often to keep every trade (over {MAX_TRADES:,} so far, "
                    f"at {when}). Narrow the universe or shorten the period."
                )
    short = settings.entry.side == "short"
    book = {"pnl": np.zeros(len(sessions)), "positions": peaks,
            "shorts": peaks if short else np.zeros(len(sessions), dtype=np.int32)}  # fmt: skip
    counts = {"signals": asked, "entered": made_so_far, "sessions": len(jobs)}
    if not parts:
        empty = pd.DataFrame(columns=["ticker", "signal_date", "entry_date", "exit_date", "reason"])
        return empty, book, look, counts
    row, col, t_in, t_out, paid, got, reason, passive = (
        np.concatenate(p) for p in zip(*parts, strict=True)
    )
    shares = np.maximum(np.floor(settings.book.position_size / paid), 1)
    value = shares * paid
    move = got / paid - 1
    gross = -move if short else move
    normal = adv[row, col].astype(np.float64)
    spread = day.fill != "worst"
    taking = np.zeros(len(paid), dtype=np.int8)
    fee_in, slip_in = order_costs(model, sell=short, price=paid, shares=shares, adv=normal,
                                  kind=taking, spread=spread)  # fmt: skip
    kind = np.where(passive, 1, np.where(reason == AT_CLOSE, 2, 0)).astype(np.int8)
    fee_out, slip_out = order_costs(model, sell=not short, price=got, shares=shares, adv=normal,
                                    kind=kind, spread=spread)  # fmt: skip
    cost = fee_in + slip_in + fee_out + slip_out
    net = gross - cost / value
    days = sessions[row].astype("datetime64[D]")
    clock = lambda minutes: np.char.add(  # noqa: E731
        np.char.add(np.char.zfill((minutes // 60).astype(str), 2), ":"),
        np.char.zfill((minutes % 60).astype(str), 2),
    )
    static = data._static
    table = pd.DataFrame({
        "ticker": np.asarray(data.columns)[col],
        "name": static["name"].to_numpy()[col], "sector": static["sector"].to_numpy()[col],
        "signal_date": days, "entry_date": days, "exit_date": days,
        "sessions": np.ones(len(row), dtype=np.int64), "reason": reason_names(reason),
        "entry_price": paid, "exit_price": got, "shares": shares.astype(np.int64), "value": value,
        "gross": gross, "net": net, "net_2x": gross - (cost + slip_in + slip_out) / value,
        "profit": value * net, "benchmark": 0.0, "over": net,
        "taken": True, "priority": 0.0, "side": "short" if short else "long",
        "entry_time": clock(t_in), "exit_time": clock(t_out),
    })  # fmt: skip
    np.add.at(book["pnl"], row, table["profit"].to_numpy())
    return table, book, look, counts
