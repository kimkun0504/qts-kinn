import importlib.util
import random
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pytest

from kinn import after_hours_paper as ahp
from kinn import premarket_fade_paper as pfp

TOOL = Path(__file__).resolve().parents[1] / "tools" / "owner" / "paper_premarket_fade.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("paper_premarket_fade", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def ms(day: date, minute: int) -> int:
    local = datetime(day.year, day.month, day.day, minute // 60, minute % 60, tzinfo=ahp.NEW_YORK)
    return int(local.timestamp() * 1000)


def research_trade(minute, high, low, price, volume, official, prev_close):
    """research/claude/premarket_fade.py: month_job's premarket aggregates and trade()'s entry
    and "close" exit, copied line for line (numpy arrays of one day's bars)."""
    READ, OPEN = 568, 570
    pre = minute < READ
    if not pre.any():
        return None
    last = price[pre][np.argmax(minute[pre])]
    dollars = float(np.dot(price[pre], volume[pre]))
    at = np.flatnonzero((minute >= READ) & (minute < OPEN))
    before = np.flatnonzero(minute < READ)
    if not len(at) or not len(before):
        return None
    e = int(at[0])
    entry = float(low[e])
    if entry <= 0:
        return None
    return {"last": float(last), "move": float(last) / prev_close - 1, "pre_dollars": dollars,
            "entry": entry, "entry_dollars": float(price[e] * volume[e]),
            "close": 1 - official / entry}  # fmt: skip


def test_the_reading_is_the_research_reading():
    rng = random.Random(5)
    checked = 0
    for _ in range(400):
        minutes = sorted(rng.sample(range(240, 980), rng.randint(1, 60)))
        if rng.random() < 0.6:
            minutes = sorted(set(minutes) | {568})
        rows = []
        for m in minutes:
            close = rng.uniform(2, 8)
            rows.append(
                (m, close * 1.03, close * 0.97, close, float(rng.choice([100, 5000, 40000])))
            )
        prev_close, official = rng.uniform(2, 5), rng.uniform(2, 8)
        mine = pfp.reading([ahp.MinuteBar(*r) for r in rows], prev_close)
        arr = [np.array([r[i] for r in rows], dtype=float) for i in range(5)]
        theirs = research_trade(*arr, official, prev_close)
        assert (mine is None) == (theirs is None)
        if mine is None:
            continue
        checked += 1
        for name in ("last", "move", "pre_dollars", "entry", "entry_dollars"):
            assert mine[name] == pytest.approx(theirs[name]), name
        signal = {**mine, "adv": 5e6}
        pfp.settle(signal, official)
        assert signal["gross"] == pytest.approx(theirs["close"])
    assert checked > 50


def read(move=0.6, dollars=80_000.0):
    return {"last": 3.2, "move": move, "pre_dollars": dollars, "entry": 3.0,
            "entry_minute": 568, "entry_dollars": 9000.0, "worst": 3.5}  # fmt: skip


def test_signal_bounds_and_reasons():
    assert pfp.is_signal(read(), 2.0, "CS", 1e8) == (True, "signal")
    assert pfp.is_signal(read(0.50), 2.0, "CS", 1e8)[0]
    assert "not up 50%" in pfp.is_signal(read(0.499), 2.0, "CS", 1e8)[1]
    assert "traded before" in pfp.is_signal(read(dollars=49_999.0), 2.0, "CS", 1e8)[1]
    assert "market value" in pfp.is_signal(read(), 2.0, "CS", 3e8)[1]
    assert "market value" in pfp.is_signal(read(), 2.0, "CS", 4.9e7)[1]
    assert "common" in pfp.is_signal(read(), 2.0, "WARRANT", 1e8)[1]
    assert "$1" in pfp.is_signal(read(), 0.99, "CS", 1e8)[1]
    assert pfp.is_signal(None, 2.0, "CS", 1e8)[0] is False


def test_settle_charges_the_research_costs():
    s = {**read(), "adv": 5e5}
    pfp.settle(s, 2.7)
    assert s["net"] == pytest.approx(0.1 - 2 * min(0.01, 0.0035 / 3.0) - 0.0025)
    assert s["worst_against"] == pytest.approx(3.5 / 3.0 - 1)


def test_a_session_read_again_keeps_the_borrow_note(tmp_path, monkeypatch):
    monkeypatch.setenv("KINN_PAPER_DIR", str(tmp_path))
    state = pfp.new_state()
    row = {"day": "2026-12-15", "symbol": "POP", "market_cap": 1e8, "adv": 1e6, **read()}
    pfp.record(state, date(2026, 12, 15), [row], [])
    state["signals"][0]["borrow"] = "yes, 40%"
    pfp.record(state, date(2026, 12, 15), [dict(row, borrow=None)], [])
    assert state["signals"][0]["borrow"] == "yes, 40%"
    assert pfp.borrowable("Yes, 40%") is True and pfp.borrowable("no") is False
    assert pfp.borrowable(None) is None
    folder = pfp.paper_dir(tmp_path)
    pfp.save(folder, state)
    assert "Borrow recorded on 1 of 1; available on 1." in (folder / "report.md").read_text()


def test_tool_finds_a_signal_from_fetched_answers(monkeypatch, tmp_path):
    tool = load_tool()
    day, prev = date(2026, 12, 15), date(2026, 12, 14)
    grouped = {
        day: {
            "POP": tool.cbp.DayBar(3.2, 3.4, 2.5, 2.6, 1e6),
            "BIG": tool.cbp.DayBar(1, 1, 1, 1, 1),
        },
        prev: {"POP": tool.cbp.DayBar(2, 2, 2, 2.0, 1e5), "BIG": tool.cbp.DayBar(1, 1, 1, 1, 1)},
    }
    monkeypatch.setattr(tool, "grouped", lambda d, key, folder: grouped.get(d))
    minutes = [
        {"t": ms(day, 500), "h": 3.1, "l": 3.0, "c": 3.05, "v": 30_000},
        {"t": ms(day, 568), "h": 3.2, "l": 3.1, "c": 3.15, "v": 2000},
        {"t": ms(day, 700), "h": 3.4, "l": 2.9, "c": 3.0, "v": 2000},
    ]
    daily = [{"t": ms(prev, 0), "c": 2.0, "v": 1e5}, {"t": ms(day, 0), "c": 2.6, "v": 1e6}]

    def massive(route, key, **query):
        if "/minute/" in route:
            return {"results": minutes}
        if "/range/1/day/" in route:
            return {"results": daily}
        return {"results": {"type": "CS", "market_cap": 1.2e8}}

    monkeypatch.setattr(tool.tool, "massive", massive)
    signals, screened = tool.session(day, "key", tmp_path)
    assert [s["symbol"] for s in signals] == ["POP"] and screened == []
    s = signals[0]
    assert s["move"] == pytest.approx(3.05 / 2.0 - 1) and s["entry"] == 3.1
    assert s["gross"] == pytest.approx(1 - 2.6 / 3.1)
    assert s["worst_against"] == pytest.approx(3.4 / 3.1 - 1)
