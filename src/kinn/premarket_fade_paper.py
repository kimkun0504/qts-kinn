"""Paper trading for the premarket fade's one lead (strategies/premarket_fade/PAPER.md).

On a session D, a company of $50M to $300M whose last trade before 09:28 is 50% or more over
the previous close, with $50,000 traded before 09:28, is sold short at the low of the 09:28
minute and bought back at the official close. Nothing here sends an order or touches the
network or the research data: the owner's tool (``tools/owner/paper_premarket_fade.py``)
fetches the vendor's bars and hands them to these functions.

The rule is the one measured in ``research/claude/premarket_fade.py`` (``month_job`` and
``trade``, the cell "up50 small close"); a test holds these functions to that reading. Beside
the rule the ledger records what the history could not say: whether IBKR had shares to lend,
entered by the owner.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from kinn.after_hours_paper import MinuteBar

START = date(2026, 12, 14)  # the forward test reads no earlier session (PAPER.md)
READ, OPEN, CLOSE = 568, 570, 960  # 09:28, 09:30, 16:00 as minutes of the day
MOVE, CAP_MIN, CAP_MAX = 0.50, 5e7, 3e8
MIN_DOLLARS, MIN_PRICE = 50_000.0, 1.0
PRESCREEN = 1.25  # the day's high against the previous close that a candidate must reach
COMMON_STOCK = ("CS", "ADRC")


def reading(bars: list[MinuteBar], prev_close: float) -> dict | None:
    """The research's reading of the morning, or None when it allows no trade (no bar before
    09:28, or none in the 09:28 and 09:29 minutes)."""
    before = [b for b in bars if b.minute < READ]
    at = [b for b in bars if READ <= b.minute < OPEN]
    if not before or not at or prev_close <= 0:
        return None
    entry_bar = at[0]
    if entry_bar.low <= 0:
        return None
    after = [b for b in bars if entry_bar.minute < b.minute < CLOSE]
    return {
        "last": before[-1].close,
        "move": before[-1].close / prev_close - 1,
        "pre_dollars": sum(b.close * b.volume for b in before),
        "entry": entry_bar.low,
        "entry_minute": entry_bar.minute,
        "entry_dollars": entry_bar.close * entry_bar.volume,
        "worst": max((b.high for b in after), default=entry_bar.low),
    }


def is_signal(
    read: dict | None, prev_close: float, kind: str | None, market_cap: float | None
) -> tuple[bool, str]:
    """Whether a reading is a signal of the lead, and if not, why."""
    if read is None:
        return False, "no trade before 09:28 or in the 09:28 minute"
    if prev_close < MIN_PRICE or read["last"] < MIN_PRICE:
        return False, "under $1"
    if read["pre_dollars"] < MIN_DOLLARS:
        return False, f"${read['pre_dollars']:,.0f} traded before 09:28"
    if read["move"] < MOVE:
        return False, f"{100 * read['move']:+.1f}% before the open (not up 50%)"
    if kind not in COMMON_STOCK:
        return False, f"not common stock ({kind})"
    if not market_cap or not CAP_MIN <= market_cap < CAP_MAX:
        value = "unknown" if not market_cap else f"${market_cap / 1e6:,.0f}M"
        return False, f"market value {value}"
    return True, "signal"


def tier(adv: float) -> float:
    """The auction allowance on the buy-back at the close, by normal dollar volume."""
    return 0.0025 if adv < 1e6 else 0.0010 if adv < 1e7 else 0.0005 if adv < 1e8 else 0.0002


def settle(signal: dict, official: float) -> None:
    """The short's return from the entry to the official close, before and after the
    research's costs (commission both ways, the allowance on the close; no borrow fee)."""
    entry = signal["entry"]
    gross = 1 - official / entry
    signal["official"] = official
    signal["gross"] = gross
    signal["net"] = gross - 2 * min(0.01, max(0.000175, 0.0035 / entry)) - tier(signal["adv"])
    signal["worst_against"] = signal["worst"] / entry - 1


def new_state() -> dict:
    return {"strategy": "premarket_fade", "sessions": [], "signals": [], "screened": []}


def record(state: dict, day: date, signals: list[dict], screened: list[dict]) -> None:
    """Add one session; replaces it if it was recorded before (borrow notes are kept)."""
    key = day.isoformat()
    notes = {s["symbol"]: s.get("borrow") for s in state["signals"] if s["day"] == key}
    for s in signals:
        s["borrow"] = s.get("borrow") or notes.get(s["symbol"])
    state["signals"] = [s for s in state["signals"] if s["day"] != key] + signals
    state["screened"] = [s for s in state["screened"] if s["day"] != key] + screened
    state["sessions"] = sorted(set(state["sessions"]) | {key})


def borrowable(note: str | None) -> bool | None:
    """What the owner wrote: "yes, 35%" is borrowable, "no" is not, nothing is unknown."""
    if not note:
        return None
    return note.strip().lower().startswith("yes")


def report(state: dict) -> str:
    done = [s for s in state["signals"] if s.get("net") is not None]
    noted = [borrowable(s.get("borrow")) for s in state["signals"]]
    known = [n for n in noted if n is not None]
    lines = [
        "# Paper ledger: premarket fade (the lead)",
        "",
        "A company of $50M to $300M up 50% or more at 09:28; sold short at the low of the 09:28",
        "minute, bought back at the official close. Paper only. Plan and bars:",
        "strategies/premarket_fade/PAPER.md (read at 50 settled signals or on 2027-06-30).",
        "",
        f"Sessions recorded: {len(state['sessions'])}. Signals: {len(state['signals'])} "
        f"({len(done)} settled).",
    ]
    if done:
        net = [s["net"] for s in done]
        lines.append(
            f"Settled: average {100 * sum(net) / len(net):+.2f}% after costs (no borrow fee); "
            f"{sum(n > 0 for n in net)} of {len(net)} made money; worst "
            f"{100 * min(net):+.1f}%."
        )
    lines.append(
        f"Borrow recorded on {len(known)} of {len(state['signals'])}"
        + (f"; available on {sum(known)}." if known else ".")
    )
    lines += [
        "",
        "| Session | Stock | Value | Up at 09:28 | Sold at | Entry minute $ | Close "
        "| After costs | Worst against | Borrow (IBKR) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(state["signals"], key=lambda s: (s["day"], s["symbol"])):
        out = "" if s.get("net") is None else f"{100 * s['net']:+.2f}%"
        close = "" if s.get("official") is None else f"${s['official']:.2f}"
        worst = "" if s.get("worst_against") is None else f"{100 * s['worst_against']:+.0f}%"
        lines.append(
            f"| {s['day']} | {s['symbol']} | ${s['market_cap'] / 1e6:,.0f}M "
            f"| {100 * s['move']:+.0f}% | ${s['entry']:.2f} | ${s['entry_dollars']:,.0f} "
            f"| {close} | {out} | {worst} | {s.get('borrow') or 'not recorded'} |"
        )
    lines += [
        "",
        "Record what IBKR showed at 09:28 for each signal (shares to borrow and the fee, and",
        'whether the short-sale circuit breaker was on) with `--borrow SYMBOL="yes, 35%"` or',
        '`--borrow SYMBOL="no"`: borrow decides whether this trade exists.',
        "",
    ]
    return "\n".join(lines)


def paper_dir(runs_dir: Path) -> Path:
    """Beside the run store, outside the repository, as the other ledgers."""
    return Path(os.environ.get("KINN_PAPER_DIR") or runs_dir.parent / "paper") / "premarket_fade"


def load_state(folder: Path) -> dict:
    path = folder / "state.json"
    return json.loads(path.read_text()) if path.exists() else new_state()


def save(folder: Path, state: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=1) + "\n")
    os.replace(tmp, folder / "state.json")
    (folder / "report.md").write_text(report(state))
