"""Paper trading for closing bids (strategies/closing_bids, the lead of 17 November).

On a session D, a company of $2B or more closes 2% to 30% under its 15:49 price, in a closing
auction that traded $50,000 or more and printed around the official close, with no results
8-K due from noon on D to the next open. The paper trade buys at the official close (a
limit-on-close order at the 15:49 price less 2%, as the research) and sells at the next open.
Nothing here sends an order or touches the network or the research data: the owner's tool
(``tools/owner/paper_closing_bids.py``) fetches the vendor's bars and the SEC's filings and
hands them to these functions.

The rule is the one measured in ``research/claude/closing_bids.py`` (the cell "2% large open")
and fixed for the forward test in ``strategies/closing_bids/PAPER.md``; a test holds these
functions to the research's reading. Beside the rule the ledger records what the history could
not say: where each stock was at 15:45, before the exchanges' cut-off for such orders.
"""

from __future__ import annotations

import json
import os
import statistics
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from kinn.after_hours_paper import NEW_YORK, MinuteBar

START = date(2026, 12, 14)  # the forward test reads no earlier session (PAPER.md)
BEFORE_FIRST, BEFORE_LAST = 940, 949  # the 15:49 price: last bar from 15:40 to 15:49
AUCTION_FIRST, AUCTION_LAST = 960, 965  # where the closing auction prints
SCAN = 944  # the 15:44 bar ends at 15:45: the price a scan before the cut-off sees
DEPTH, FLOOR = 0.02, 0.30
CAP_MIN = 2e9
MIN_ADV, MIN_PRICE, MIN_AUCTION = 250_000.0, 1.0, 50_000.0
ADV_SESSIONS = 20
NOON, OPEN = 720, 570
EARNINGS_ITEM = "2.02"
HEDGE_COST = 0.0003  # the research's charge for the SPY side
COMMON_STOCK = ("CS", "ADRC")


@dataclass(frozen=True)
class DayBar:
    open: float
    high: float
    low: float
    close: float
    volume: float


Window = dict[date, dict[str, DayBar]]


def day_bars(results: list[dict] | None) -> dict[str, DayBar]:
    """The vendor's grouped daily bars for one session (unadjusted), as {symbol: DayBar}."""
    out = {}
    for r in results or []:
        try:
            bar = DayBar(float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r["v"]))
        except (KeyError, TypeError, ValueError):
            continue
        if bar.low > 0 and bar.close > 0 and bar.volume > 0:
            out[r["T"]] = bar
    return out


def normal_volume(own: list[DayBar]) -> float:
    """Normal dollar volume: the median close × volume of the last ``ADV_SESSIONS`` sessions
    before the day (the panel's ``adv20_prev``)."""
    return statistics.median(b.close * b.volume for b in own[-ADV_SESSIONS:])


def prescreen(window: Window, day: date) -> list[dict]:
    """Every stock the daily bars cannot rule out. The 15:49 price is at most the day's high,
    so a close 2% under it is at least 2% under the high."""
    earlier = sorted(d for d in window if d < day)
    out = []
    for symbol, bar in sorted(window.get(day, {}).items()):
        if bar.close < MIN_PRICE or bar.close > (1 - DEPTH) * bar.high:
            continue
        own = [window[d][symbol] for d in earlier if symbol in window[d]]
        if len(own) < ADV_SESSIONS:
            continue
        adv = normal_volume(own)
        if adv < MIN_ADV:
            continue
        out.append(
            {"symbol": symbol, "official": bar.close, "adv": adv, "prev_close": own[-1].close}
        )
    return out


def _last_close(bars: list[MinuteBar], first: int, last: int) -> float | None:
    inside = [b for b in bars if first <= b.minute <= last]
    return inside[-1].close if inside else None


def reading(bars: list[MinuteBar], official: float) -> dict | None:
    """The research's reading of the session's end from its minute bars, or None when there is
    no 15:49 price or no auction minutes. ``late`` is the official close against the 15:49
    price; the scan fields are where the stock was at 15:45 (not part of the rule)."""
    before = _last_close(bars, BEFORE_FIRST, BEFORE_LAST)
    auction = [b for b in bars if AUCTION_FIRST <= b.minute <= AUCTION_LAST]
    if before is None or before <= 0 or not auction:
        return None
    return {
        "before": before,
        "late": official / before - 1,
        "auction": sum(b.close * b.volume for b in auction),
        "print_low": min(b.low for b in auction),
        "print_high": max(b.high for b in auction),
        "at_1540": _last_close(bars, OPEN, BEFORE_FIRST - 1),
        "at_1545": _last_close(bars, OPEN, SCAN),
    }


def results_due(submissions: dict, day: date, next_day: date) -> bool:
    """Whether a results 8-K (item 2.02) was accepted from noon on ``day`` to the open of
    ``next_day``, New York time (the research's ``results_due``)."""
    recent = (submissions.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    items = recent.get("items") or [""] * len(forms)
    accepted = recent.get("acceptanceDateTime") or [None] * len(forms)
    start = (day, NOON)
    end = (next_day, OPEN)
    for i, form in enumerate(forms):
        if form != "8-K" or EARNINGS_ITEM not in (items[i] or "").split(",") or not accepted[i]:
            continue
        try:
            when = datetime.fromisoformat(accepted[i].replace("Z", "+00:00")).astimezone(NEW_YORK)
        except ValueError:
            continue
        if start <= (when.date(), when.hour * 60 + when.minute) < end:
            return True
    return False


def is_signal(
    read: dict | None, official: float, kind: str | None, market_cap: float | None, due: bool
) -> tuple[bool, str]:
    """Whether a reading is a fill of the rule, and if not, why."""
    if read is None:
        return False, "no 15:49 price or no auction minutes"
    if read["late"] > -DEPTH:
        return False, f"{100 * read['late']:+.1f}% from 15:49 to the close"
    if read["late"] < -FLOOR:
        return False, "more than 30% under the 15:49 price (bad data)"
    if kind not in COMMON_STOCK:
        return False, f"not common stock ({kind})"
    if not market_cap or market_cap < CAP_MIN:
        value = "unknown" if not market_cap else f"${market_cap / 1e6:,.0f}M"
        return False, f"market value {value}"
    if read["auction"] < MIN_AUCTION:
        return False, f"${read['auction']:,.0f} in the auction minutes"
    if not read["print_low"] <= official <= read["print_high"]:
        return False, "the close is outside the auction's prints"
    if due:
        return False, "results due"
    return True, "signal"


# Screens a limit-on-close order could not have applied: they are known only after the 15:50
# cut-off, so a live order at 98% of the 15:49 price fills whether or not they pass. Fills
# screened out for these reasons are settled too, for the "every live fill" line.
AFTER_CUTOFF = ("more than 30% under", "in the auction minutes", "outside the auction's prints",
                "results due")  # fmt: skip


def would_fill_live(why: str) -> bool:
    """Whether a fill screened out for ``why`` is one a live order would still have filled."""
    return any(reason in why for reason in AFTER_CUTOFF)


def tier(adv: float) -> float:
    """The auction allowance a side, by normal dollar volume (as the research)."""
    return 0.0025 if adv < 1e6 else 0.0010 if adv < 1e7 else 0.0005 if adv < 1e8 else 0.0002


def cost(price: float, adv: float) -> float:
    """Round trip: the allowance and commission each way, on the official close."""
    return 2 * (tier(adv) + min(0.01, max(0.000175, 0.0035 / price)))


def settle(signal: dict, close: float, next_open: float, spy: tuple[float, float] | None) -> None:
    """Fill a signal from the stock's close on the day and open on the next session, both from
    the same adjusted series, and SPY's (close, next open) for the hedged line."""
    gross = next_open / close - 1
    signal["gross"] = gross
    signal["net"] = gross - cost(signal["official"], signal["adv"])
    if spy:
        market = spy[1] / spy[0] - 1
        signal["spy_night"] = market
        signal["hedged"] = signal["net"] - market - HEDGE_COST


def new_state() -> dict:
    return {"strategy": "closing_bids", "sessions": [], "signals": [], "screened": []}


def record(state: dict, day: date, signals: list[dict], screened: list[dict]) -> None:
    """Add one session; replaces it if it was recorded before."""
    key = day.isoformat()
    state["signals"] = [s for s in state["signals"] if s["day"] != key] + signals
    state["screened"] = [s for s in state["screened"] if s["day"] != key] + screened
    state["sessions"] = sorted(set(state["sessions"]) | {key})


def pending(state: dict) -> list[dict]:
    """Fills to settle: the rule's, and the screened ones a live order would have filled."""
    live = [s for s in state["screened"] if would_fill_live(s.get("why", ""))]
    return [s for s in state["signals"] + live if s.get("net") is None]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def report(state: dict) -> str:
    done = [s for s in state["signals"] if s.get("net") is not None]
    lines = [
        "# Paper ledger: closing bids",
        "",
        "A company of $2B or more closing 2% to 30% under its 15:49 price, no results due;",
        "bought at the official close, sold at the next open. Paper only. Plan and bars:",
        "strategies/closing_bids/PAPER.md (read at 40 settled fills or on 2027-06-30).",
        "",
        f"Sessions recorded: {len(state['sessions'])}. Fills: {len(state['signals'])} "
        f"({len(done)} settled, {len(state['signals']) - len(done)} waiting for the open).",
    ]
    if done:
        net = [s["net"] for s in done]
        lines.append(
            f"Settled: average {100 * _mean(net):+.2f}% after costs; "
            f"{sum(n > 0 for n in net)} of {len(net)} made money."
        )
        hedged = [s["hedged"] for s in done if s.get("hedged") is not None]
        if hedged:
            lines.append(f"With SPY sold against it: average {100 * _mean(hedged):+.2f}%.")
    unchecked = [s for s in done if s.get("results_checked") is False]
    if unchecked:
        lines.append(
            f"Results check not made (no SEC number, or the SEC had no record): "
            f"{len(unchecked)} of {len(done)}; counted as clean."
        )
    live = done + [s for s in state["screened"]
                   if would_fill_live(s.get("why", "")) and s.get("net") is not None]  # fmt: skip
    if len(live) > len(done):
        net = [s["net"] for s in live]
        lines.append(
            f"Every order a limit-on-close would have filled ({len(live)}, including the "
            f"{len(live) - len(done)} screened out only after the cut-off): average "
            f"{100 * _mean(net):+.2f}% after costs."
        )
    scanned = [s for s in state["signals"] if s.get("at_1545") and s.get("prev_close")]
    if scanned:
        early = sum(s["at_1545"] / s["prev_close"] - 1 <= -0.01 for s in scanned)
        lines.append(
            f"Already down 1% from the previous close at 15:45: {early} of {len(scanned)} "
            "(a scan before the cut-off could have carried the order)."
        )
    days = {}
    for s in state["signals"]:
        days[s["day"]] = days.get(s["day"], 0) + 1
    busy = sum(n for n in days.values() if n >= 10)
    if state["signals"]:
        lines.append(f"Fills on sessions with ten or more: {busy} of {len(state['signals'])}.")
    lines += [
        "",
        "| Session | Stock | Value | 15:49 | Close | Late fall | At 15:45 vs prev close "
        "| Next open | After costs | SPY hedged |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(state["signals"], key=lambda s: (s["day"], s["symbol"])):
        scan = (
            ""
            if not s.get("at_1545") or not s.get("prev_close")
            else f"{100 * (s['at_1545'] / s['prev_close'] - 1):+.1f}%"
        )
        out = "waiting" if s.get("net") is None else f"{100 * s['net']:+.2f}%"
        opened = "" if s.get("next_open") is None else f"${s['next_open']:.2f}"
        hedged = "" if s.get("hedged") is None else f"{100 * s['hedged']:+.2f}%"
        lines.append(
            f"| {s['day']} | {s['symbol']} | ${s['market_cap'] / 1e9:,.1f}B | ${s['before']:.2f} "
            f"| ${s['official']:.2f} | {100 * s['late']:+.1f}% | {scan} | {opened} | {out} "
            f"| {hedged} |"
        )
    lines.append("")
    return "\n".join(lines)


def paper_dir(runs_dir: Path) -> Path:
    """Beside the run store, outside the repository, as the other ledgers."""
    return Path(os.environ.get("KINN_PAPER_DIR") or runs_dir.parent / "paper") / "closing_bids"


def load_state(folder: Path) -> dict:
    path = folder / "state.json"
    return json.loads(path.read_text()) if path.exists() else new_state()


def save(folder: Path, state: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=1) + "\n")
    os.replace(tmp, folder / "state.json")
    (folder / "report.md").write_text(report(state))
