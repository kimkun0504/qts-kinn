"""OWNER-ONLY: the paper ledger for the premarket fade's lead (strategies/premarket_fade/PAPER.md).

Run it yourself on the Mac after the close (the vendor's bars are complete by about 16:30 New
York time). It sends no order. For the session asked (by default the latest finished one) it:

1. fetches the vendor's grouped daily bars, unadjusted, for that session and the one before,
   and keeps the stocks whose high reached 25% over the previous close (a stock 50% up at
   09:28 has a high at least that far up, unless it opened far under its 09:28 price and never
   came back; that case is missed and is rare);
2. looks up each one's type and market value on the session before at Massive and keeps
   common stock worth $50M to $300M;
3. reads its adjusted daily bars (previous close, normal dollar volume, official close) and
   its minute bars from 04:00, and applies the rule: up 50% or more at 09:28 with $50,000
   traded before, sold short at the low of the 09:28 minute, bought back at the close.

Record what IBKR showed on the morning, as the plan asks:

    uv run python tools/owner/paper_premarket_fade.py --borrow 'ABCD=yes, 35%, no SSR'
    uv run python tools/owner/paper_premarket_fade.py --borrow 'ABCD=no'

    uv run python tools/owner/paper_premarket_fade.py                     # the latest session
    uv run python tools/owner/paper_premarket_fade.py --day 2026-12-15    # a given session
    uv run python tools/owner/paper_premarket_fade.py --since 2026-12-14  # every session since

Sessions before 2026-12-14 are refused: the plan reads only new sessions. The Massive key is
read from MASSIVE_API_KEY or `.env`, sent only to api.massive.com and never printed. The
ledger (state.json, report.md, bars/) is written beside the run store, in
`paper/premarket_fade/`; nothing is written to the raw or processed data.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import statistics
import urllib.parse
from datetime import date, datetime, timedelta
from pathlib import Path

from kinn import after_hours_paper as ahp
from kinn import closing_bids_paper as cbp
from kinn import premarket_fade_paper as pfp
from kinn.core.settings import load_settings

# The earnings ledger's tool holds the key handling and the guarded requests; used as is.
_spec = importlib.util.spec_from_file_location(
    "paper_earnings_drift", Path(__file__).with_name("paper_earnings_drift.py")
)
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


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


def previous_session(day: date, key: str, folder: Path) -> tuple[date, dict] | None:
    back = day - timedelta(days=1)
    while (day - back).days < 10:
        if back.weekday() < 5:
            bars = grouped(back, key, folder)
            if bars:
                return back, bars
        back -= timedelta(days=1)
    return None


def daily(symbol: str, day: date, key: str) -> list[tuple[date, float, float]]:
    """(day, close, volume), adjusted, for the 45 days to ``day``."""
    route = (f"/v2/aggs/ticker/{urllib.parse.quote(symbol)}/range/1/day/"
             f"{(day - timedelta(days=45)).isoformat()}/{day.isoformat()}")  # fmt: skip
    out = []
    for r in tool.massive(route, key, adjusted="true", sort="asc", limit=100).get("results") or []:
        try:
            when = datetime.fromtimestamp(int(r["t"]) / 1000, tz=ahp.NEW_YORK).date()
            out.append((when, float(r["c"]), float(r["v"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def session(day: date, key: str, folder: Path) -> tuple[list, list]:
    today = grouped(day, key, folder)
    if today is None:
        raise SystemExit(f"no bars for {day} yet; nothing was changed")
    found = previous_session(day, key, folder)
    if found is None:
        raise SystemExit(f"no session before {day} in the vendor's bars")
    previous, before = found
    signals, screened = [], []
    for symbol, bar in sorted(today.items()):
        prior = before.get(symbol)
        if not prior or prior.close < pfp.MIN_PRICE or bar.high < pfp.PRESCREEN * prior.close:
            continue
        details = tool.massive(f"/v3/reference/tickers/{urllib.parse.quote(symbol)}", key,
                               date=previous.isoformat()).get("results") or {}  # fmt: skip
        kind, cap = details.get("type"), details.get("market_cap")
        if kind not in pfp.COMMON_STOCK or not cap or not pfp.CAP_MIN <= cap < pfp.CAP_MAX:
            continue
        bars = daily(symbol, day, key)
        if len(bars) < 2 or bars[-1][0] != day:
            continue
        own = bars[:-1]
        prev_close, official = own[-1][1], bars[-1][1]
        adv = statistics.median(c * v for _, c, v in own[-20:])
        stock, d = urllib.parse.quote(symbol), day.isoformat()
        minutes = ahp.minute_bars(
            tool.massive(f"/v2/aggs/ticker/{stock}/range/1/minute/{d}/{d}", key,
                         adjusted="true", sort="asc", limit="50000").get("results"),
            day,
        )  # fmt: skip
        read = pfp.reading(minutes, prev_close)
        ok, why = pfp.is_signal(read, prev_close, kind, cap)
        row = {"day": d, "symbol": symbol, "market_cap": float(cap), "adv": adv,
               "prev_close": prev_close, **(read or {})}  # fmt: skip
        if ok:
            pfp.settle(row, official)
            signals.append(row)
            print(f"  signal: {symbol} {100 * read['move']:+.0f}% at 09:28, "
                  f"{100 * row['net']:+.2f}% by the close", flush=True)  # fmt: skip
        else:
            screened.append({**row, "why": why})
    return signals, screened


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--day", help="the session to read (YYYY-MM-DD); default: the latest")
    parser.add_argument("--since", help="read every session from this date to the latest")
    parser.add_argument("--redo", action="store_true", help="read again sessions already recorded")
    parser.add_argument("--borrow", action="append", default=[], help='SYMBOL="what IBKR showed"')
    args = parser.parse_args()
    folder = pfp.paper_dir(load_settings().runs_dir)
    state = pfp.load_state(folder)
    for note in args.borrow:
        symbol, _, text = note.partition("=")
        hits = [s for s in state["signals"] if s["symbol"] == symbol.strip().upper()]
        if not hits:
            raise SystemExit(f"no signal for {symbol} in the ledger")
        max(hits, key=lambda s: s["day"])["borrow"] = text.strip()  # the latest signal
    if not args.borrow or args.day or args.since:
        key = tool.api_key()
        last = date.fromisoformat(args.day) if args.day else tool.latest_finished_session()
        first = date.fromisoformat(args.since) if args.since else last
        if first < pfp.START:
            if not args.day and not args.since:
                raise SystemExit(
                    f"the latest finished session is {last}, before the forward test starts "
                    f"on {pfp.START}; today's session can be read after 16:30 New York time"
                )
            raise SystemExit(f"the forward test reads no session before {pfp.START}")
        if last > tool.latest_finished_session():
            raise SystemExit(f"{last} has not finished; it can be read after 16:30 New York time")
        done = set() if args.redo else set(state["sessions"])
        day = first
        while day <= last:
            if day.weekday() < 5 and day.isoformat() not in done:
                try:
                    signals, screened = session(day, key, folder)
                except SystemExit as stop:
                    print(f"{day}: {stop}")
                else:
                    pfp.record(state, day, signals, screened)
                    pfp.save(folder, state)
            day += timedelta(days=1)
    pfp.save(folder, state)
    print(pfp.report(state))
    print(f"Ledger: {folder}")


if __name__ == "__main__":
    main()
