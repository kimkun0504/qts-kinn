"""OWNER-ONLY: the paper ledger for closing bids (strategies/closing_bids/PAPER.md).

Run it yourself on the Mac after the close (the vendor's bars are complete by about 16:30 New
York time), and again any time after the next open to settle. It sends no order. For the
session asked (by default the latest finished one) it:

1. fetches the vendor's grouped daily bars, unadjusted, for that session and the 21 sessions
   before it (kept in the ledger folder, so later sessions fetch one day), and keeps the
   stocks that closed 2% or more under their high with $250,000 a day;
2. of those, keeps the ones worth $2B or more (market values are kept in the ledger folder for
   a month, so a session asks the vendor about new names only) and reads their minute bars:
   the 15:49 price, the closing auction's prints, and where the stock was at 15:45;
3. looks up each fill's type and market value on the session before and records it;
4. on every run, settles fills whose next session has opened: checks the SEC for a results
   8-K from noon on the session to the next open (the rule excludes those; such a fill is
   moved to the screened list with that reason), then the close and next open from the
   adjusted daily bars, with SPY over the same night. Fills screened out only by what is
   known after the 15:50 cut-off (results due, the auction's size or prints, the 30% floor)
   are settled too: a live limit-on-close order fills them, and the report shows that line.

    export SEC_USER_AGENT="Your Name you@example.com"     # the SEC asks who is calling
    uv run python tools/owner/paper_closing_bids.py                     # the latest session
    uv run python tools/owner/paper_closing_bids.py --day 2026-12-15    # a given session
    uv run python tools/owner/paper_closing_bids.py --since 2026-12-14  # every session since

Sessions before 2026-12-14 are refused: the plan reads only new sessions. The Massive key is
read from MASSIVE_API_KEY or `.env`, sent only to api.massive.com and never printed. The SEC
gets no key. The ledger (state.json, report.md, bars/, caps.json) is written beside the run
store, in `paper/closing_bids/`; nothing is written to the raw or processed data.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import time
import urllib.parse
from datetime import date, datetime, timedelta
from pathlib import Path

from kinn import after_hours_paper as ahp
from kinn import closing_bids_paper as cbp
from kinn.core.settings import load_settings

# The earnings ledger's tool holds the key handling and the guarded requests; used as is.
_spec = importlib.util.spec_from_file_location(
    "paper_earnings_drift", Path(__file__).with_name("paper_earnings_drift.py")
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

SESSIONS = cbp.ADV_SESSIONS + 2  # the session, 20 before it, one spare for a gap
CAP_MARGIN = 0.75  # a cached value this far under $2B is still read again on the day
CAP_DAYS = 30


def grouped(day: date, key: str, folder: Path) -> dict[str, cbp.DayBar] | None:
    path = folder / "bars" / f"{day.isoformat()}.json"
    if path.exists():
        return {s: cbp.DayBar(*v) for s, v in json.loads(path.read_text()).items()}
    route = f"/v2/aggs/grouped/locale/us/market/stocks/{day.isoformat()}"
    bars = cbp.day_bars(
        tool.massive(route, key, adjusted="false", include_otc="false").get("results")
    )
    if len(bars) < 1000:  # a holiday, or not finished yet
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({s: [b.open, b.high, b.low, b.close, b.volume] for s, b in bars.items()})
    )
    return bars


def window_to(last: date, key: str, folder: Path) -> cbp.Window:
    window: cbp.Window = {}
    day = last
    while len(window) < SESSIONS and (last - day).days < 3 * SESSIONS:
        if day.weekday() < 5:
            bars = grouped(day, key, folder)
            if bars:
                window[day] = bars
        day -= timedelta(days=1)
    if last not in window:
        raise SystemExit(f"no bars for {last} yet; nothing was changed")
    return window


def details(symbol: str, day: date, key: str) -> dict:
    route = f"/v3/reference/tickers/{urllib.parse.quote(symbol)}"
    return tool.massive(route, key, date=day.isoformat()).get("results") or {}


class Caps:
    """Market values by symbol, kept a month in the ledger folder."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "caps.json"
        self.rows = json.loads(self.path.read_text()) if self.path.exists() else {}

    def maybe_large(self, symbol: str, day: date, key: str) -> bool:
        row = self.rows.get(symbol)
        if not row or (day - date.fromisoformat(row["asked"])).days > CAP_DAYS:
            found = details(symbol, day, key)
            row = {"asked": day.isoformat(), "cap": found.get("market_cap") or 0.0}
            self.rows[symbol] = row
        return row["cap"] >= CAP_MARGIN * cbp.CAP_MIN

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.rows))
        os.replace(tmp, self.path)


def minute_bars(symbol: str, day: date, key: str) -> list[ahp.MinuteBar]:
    stock, d = urllib.parse.quote(symbol), day.isoformat()
    results = tool.massive(
        f"/v2/aggs/ticker/{stock}/range/1/minute/{d}/{d}",
        key,
        adjusted="false",
        sort="asc",
        limit="50000",
    ).get("results")
    return ahp.minute_bars(results, day)


def session(day: date, window: cbp.Window, key: str, caps: Caps) -> tuple[list, list]:
    previous = max(d for d in window if d < day)
    signals, screened = [], []
    for c in cbp.prescreen(window, day):
        if not caps.maybe_large(c["symbol"], previous, key):
            continue
        read = cbp.reading(minute_bars(c["symbol"], day, key), c["official"])
        if read is None or read["late"] > -cbp.DEPTH:
            continue
        found = details(c["symbol"], previous, key)
        ok, why = cbp.is_signal(
            read, c["official"], found.get("type"), found.get("market_cap"), due=False
        )
        row = {
            **c,
            **read,
            "day": day.isoformat(),
            "cik": found.get("cik"),
            "market_cap": found.get("market_cap") or 0.0,
        }
        if ok:
            signals.append(row)
            print(f"  fill: {c['symbol']} {100 * read['late']:+.1f}% into the close", flush=True)
        else:
            screened.append({**row, "why": why})
    return signals, screened


def daily(symbol: str, start: date, end: date, key: str) -> list[tuple[date, float, float]]:
    route = (f"/v2/aggs/ticker/{urllib.parse.quote(symbol)}/range/1/day/"
             f"{start.isoformat()}/{end.isoformat()}")  # fmt: skip
    out = []
    for r in tool.massive(route, key, adjusted="true", sort="asc", limit=50).get("results") or []:
        try:
            when = datetime.fromtimestamp(int(r["t"]) / 1000, tz=cbp.NEW_YORK).date()
            out.append((when, float(r["o"]), float(r["c"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def close_and_next_open(symbol: str, day: date, key: str) -> tuple[date, float, float] | None:
    bars = daily(symbol, day, day + timedelta(days=10), key)
    if len(bars) < 2 or bars[0][0] != day:
        return None
    return bars[1][0], bars[0][2], bars[1][1]


def results_check(s: dict, day: date, next_day: date, agent: str) -> bool | None:
    """Whether results were due for the fill; None when it cannot be checked (no SEC number,
    or the SEC has no record of it). A failed request raises, and the fill waits a run."""
    if not s.get("cik"):
        return None
    url = f"https://data.sec.gov/submissions/CIK{int(s['cik']):010d}.json"
    found = tool.get_json(url, "data.sec.gov", {"User-Agent": agent})
    time.sleep(0.15)  # the SEC allows ten requests a second
    if not found:
        return None
    return cbp.results_due(found, day, next_day)


def settle_all(state: dict, key: str, agent: str) -> None:
    """Settle every fill whose next session has opened, the screened ones a live order would
    have filled included. Each fill is its own step: one that cannot be read waits a run."""
    for s in cbp.pending(state):
        day = date.fromisoformat(s["day"])
        try:
            found = close_and_next_open(s["symbol"], day, key)
            if not found:
                continue
            next_day, close, opened = found
            due = s.get("why") == "results due" or results_check(s, day, next_day, agent)
            spy = close_and_next_open("SPY", day, key)
        except tool.FetchError as error:
            print(f"  {s['symbol']} {s['day']}: not settled yet ({error})", flush=True)
            continue
        s["results_checked"] = due is not None
        if due and s in state["signals"]:
            state["signals"].remove(s)
            s["why"] = "results due"
            state["screened"].append(s)
        s["next_day"], s["next_open"] = next_day.isoformat(), opened
        cbp.settle(s, close, opened, (spy[1], spy[2]) if spy and spy[0] == next_day else None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", help="the session to read (YYYY-MM-DD); default: the latest")
    parser.add_argument("--since", help="read every session from this date to the latest")
    parser.add_argument("--redo", action="store_true", help="read again sessions already recorded")
    args = parser.parse_args()
    agent = os.environ.get("SEC_USER_AGENT") or raise_agent()
    key = tool.api_key()
    folder = cbp.paper_dir(load_settings().runs_dir)
    state = cbp.load_state(folder)
    caps = Caps(folder)
    last = date.fromisoformat(args.day) if args.day else tool.latest_finished_session()
    first = date.fromisoformat(args.since) if args.since else last
    if first < cbp.START:
        if not args.day and not args.since:
            raise SystemExit(
                f"the latest finished session is {last}, before the forward test starts on "
                f"{cbp.START}; today's session can be read after 16:30 New York time"
            )
        raise SystemExit(f"the forward test reads no session before {cbp.START}")
    if last > tool.latest_finished_session():
        raise SystemExit(f"{last} has not finished; it can be read after 16:30 New York time")
    done = set() if args.redo else set(state["sessions"])
    day = first
    while day <= last:
        if day.weekday() < 5 and day.isoformat() not in done and ahp.early_close(day):
            print(f"{day}: closes at 13:00; the rule reads a 16:00 close, so it is not read")
        elif day.weekday() < 5 and day.isoformat() not in done:
            try:
                window = window_to(day, key, folder)
            except SystemExit as stop:
                print(f"{day}: {stop}")
            else:
                signals, screened = session(day, window, key, caps)
                cbp.record(state, day, signals, screened)
                cbp.save(folder, state)
                caps.save()
        day += timedelta(days=1)
    settle_all(state, key, agent)
    cbp.save(folder, state)
    caps.save()
    print(cbp.report(state))
    print(f"Ledger: {folder}")


def raise_agent() -> str:
    raise SystemExit(
        'Set SEC_USER_AGENT first, e.g. export SEC_USER_AGENT="Your Name you@example.com"'
    )


if __name__ == "__main__":
    main()
