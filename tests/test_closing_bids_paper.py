import importlib.util
import random
from datetime import date, datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pytest

from kinn import after_hours_paper as ahp
from kinn import closing_bids_paper as cbp

TOOL = Path(__file__).resolve().parents[1] / "tools" / "owner" / "paper_closing_bids.py"
AGENT = "Test Agent test@example.com"


def load_tool():
    spec = importlib.util.spec_from_file_location("paper_closing_bids", TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def ms(day: date, minute: int) -> int:
    local = datetime(day.year, day.month, day.day, minute // 60, minute % 60, tzinfo=ahp.NEW_YORK)
    return int(local.timestamp() * 1000)


def test_the_reading_is_the_research_sql():
    """The 15:49 price, auction dollars and print range equal research/claude/closing_bids.py's
    aggregates (its SQL, run on the same random bars)."""
    rng = random.Random(11)
    checked = 0
    for _ in range(300):
        minutes = sorted(rng.sample(range(930, 985), rng.randint(1, 40)))
        rows = []
        for m in minutes:
            close = rng.uniform(20, 40)
            rows.append((m, close * 1.01, close * 0.99, close, float(rng.choice([10, 500, 9000]))))
        bars = [ahp.MinuteBar(*r) for r in rows]
        official = rng.uniform(19, 41)
        mine = cbp.reading(bars, official)
        names = ("minute_et", "high", "low", "close", "volume")
        minute_rows = pa.table({n: [r[i] for r in rows] for i, n in enumerate(names)})  # noqa: F841
        theirs = duckdb.sql(
            """select arg_max(close, minute_et) filter (where minute_et between 940 and 949),
                      sum(close * volume) filter (where minute_et between 960 and 965),
                      min(low) filter (where minute_et between 960 and 965),
                      max(high) filter (where minute_et between 960 and 965)
               from minute_rows"""
        ).fetchall()[0]
        if theirs[0] is None or theirs[1] is None:
            assert mine is None
            continue
        checked += 1
        assert mine["before"] == pytest.approx(theirs[0])
        assert mine["late"] == pytest.approx(official / theirs[0] - 1)
        assert mine["auction"] == pytest.approx(theirs[1])
        assert (mine["print_low"], mine["print_high"]) == pytest.approx(theirs[2:])
    assert checked > 50


def good_read(late=-0.03):
    return {"before": 100.0, "late": late, "auction": 1e6, "print_low": 90.0,
            "print_high": 100.0, "at_1540": 100.0, "at_1545": 99.5}  # fmt: skip


def test_signal_bounds_and_reasons():
    assert cbp.is_signal(good_read(), 97.0, "CS", 5e9, False) == (True, "signal")
    assert cbp.is_signal(good_read(-0.02), 98.0, "CS", 5e9, False)[0]
    assert not cbp.is_signal(good_read(-0.019), 98.1, "CS", 5e9, False)[0]
    assert "bad data" in cbp.is_signal(good_read(-0.31), 69.0, "CS", 5e9, False)[1]
    assert "common" in cbp.is_signal(good_read(), 97.0, "ETF", 5e9, False)[1]
    assert "market value" in cbp.is_signal(good_read(), 97.0, "CS", 1.9e9, False)[1]
    assert "auction" in cbp.is_signal({**good_read(), "auction": 49_999.0}, 97.0, "CS", 5e9,
                                      False)[1]  # fmt: skip
    assert "prints" in cbp.is_signal(good_read(), 89.0, "CS", 5e9, False)[1]
    assert cbp.is_signal(good_read(), 97.0, "CS", 5e9, True) == (False, "results due")
    assert cbp.is_signal(None, 97.0, "CS", 5e9, False)[0] is False


def subs(*accepted: str) -> dict:
    return {"filings": {"recent": {"form": ["8-K"] * len(accepted),
                                   "items": ["2.02,9.01"] * len(accepted),
                                   "acceptanceDateTime": list(accepted)}}}  # fmt: skip


def test_results_due_is_noon_to_the_next_open_new_york_time():
    day, nxt = date(2026, 12, 18), date(2026, 12, 21)  # a Friday and the Monday after
    assert not cbp.results_due(subs("2026-12-18T16:59:00.000Z"), day, nxt)  # 11:59 ET
    assert cbp.results_due(subs("2026-12-18T17:00:00.000Z"), day, nxt)  # 12:00 ET
    assert cbp.results_due(subs("2026-12-20T15:00:00.000Z"), day, nxt)  # the Sunday
    assert cbp.results_due(subs("2026-12-21T14:29:00.000Z"), day, nxt)  # 09:29 Monday
    assert not cbp.results_due(subs("2026-12-21T14:30:00.000Z"), day, nxt)  # 09:30 Monday
    other = subs("2026-12-18T21:00:00.000Z")
    other["filings"]["recent"]["items"] = ["5.02"]
    assert not cbp.results_due(other, day, nxt)


def test_settle_charges_the_research_costs_and_hedges_with_spy():
    s = {"official": 50.0, "adv": 5e7}
    cbp.settle(s, 50.0, 51.0, (600.0, 603.0))
    cost = 2 * (0.0005 + max(0.000175, 0.0035 / 50.0))
    assert s["net"] == pytest.approx(0.02 - cost)
    assert s["hedged"] == pytest.approx(0.02 - cost - 0.005 - 0.0003)


def test_prescreen_needs_a_close_two_percent_under_the_high_and_normal_volume():
    days = [date(2026, 11, 2) + __import__("datetime").timedelta(days=i) for i in range(30)]
    days = [d for d in days if d.weekday() < 5][:22]
    window = {d: {"AAA": cbp.DayBar(10, 10.5, 9.5, 10, 1e5), "BBB": cbp.DayBar(10, 10, 9, 10, 1e3)}
              for d in days}  # fmt: skip
    last = days[-1]
    window[last] = {"AAA": cbp.DayBar(10, 10.5, 9.0, 10.29, 1e5),
                    "BBB": cbp.DayBar(10, 10.5, 9.0, 9.5, 1e3)}  # fmt: skip
    assert [c["symbol"] for c in cbp.prescreen(window, last)] == ["AAA"]
    window[last]["AAA"] = cbp.DayBar(10, 10.5, 9.0, 10.3, 1e5)  # 1.9% under the high
    assert cbp.prescreen(window, last) == []


def test_ledger_records_and_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("KINN_PAPER_DIR", str(tmp_path))
    folder = cbp.paper_dir(tmp_path)
    state = cbp.new_state()
    row = {"day": "2026-12-15", "symbol": "BIG", "market_cap": 9e9, "official": 97.0,
           "adv": 2e8, "prev_close": 100.0, **good_read()}  # fmt: skip
    cbp.record(state, date(2026, 12, 15), [row], [])
    cbp.record(state, date(2026, 12, 15), [dict(row)], [])  # a session read again
    cbp.settle(state["signals"][0], 97.0, 99.0, (600.0, 600.0))
    cbp.save(folder, state)
    page = (folder / "report.md").read_text()
    assert len(cbp.load_state(folder)["signals"]) == 1
    assert "| 2026-12-15 | BIG | $9.0B |" in page and "1 of 1 made money" in page
    assert "Already down 1% from the previous close at 15:45: 0 of 1" in page


def test_tool_records_a_fill_from_fetched_answers(monkeypatch, tmp_path):
    tool = load_tool()
    day = date(2026, 12, 15)
    days = []
    d = day
    while len(days) < 22:
        if d.weekday() < 5:
            days.append(d)
        d = d - __import__("datetime").timedelta(days=1)
    window = {d: {"BIG": cbp.DayBar(100, 101, 99, 100, 1e6)} for d in days[1:]}
    window[day] = {"BIG": cbp.DayBar(100, 101, 96, 97.0, 1e6),
                   "FLAT": cbp.DayBar(100, 100.5, 99, 100, 1e6)}  # fmt: skip
    minutes = [
        {"t": ms(day, 944), "h": 99.5, "l": 99.0, "c": 99.0, "v": 1000},
        {"t": ms(day, 949), "h": 99.6, "l": 99.4, "c": 99.5, "v": 1000},
        {"t": ms(day, 960), "h": 97.2, "l": 96.8, "c": 97.0, "v": 50_000},
    ]

    def massive(route, key, **query):
        if "/minute/" in route:
            return {"results": minutes}
        return {"results": {"type": "CS", "market_cap": 5e9, "cik": 77}}

    monkeypatch.setattr(tool.tool, "massive", massive)
    caps = tool.Caps(tmp_path)
    signals, screened = tool.session(day, window, "key", caps)
    assert [s["symbol"] for s in signals] == ["BIG"] and screened == []
    assert signals[0]["late"] == pytest.approx(97.0 / 99.5 - 1)
    assert signals[0]["at_1545"] == 99.0 and signals[0]["cik"] == 77


def test_tool_refuses_sessions_before_the_plan(monkeypatch):
    tool = load_tool()
    monkeypatch.setenv("SEC_USER_AGENT", "Kun Kim kun@example.com")
    monkeypatch.setattr(tool.tool, "api_key", lambda: "key")
    monkeypatch.setattr("sys.argv", ["x", "--since", "2026-12-01", "--day", "2026-12-15"])
    with pytest.raises(SystemExit, match="no session before"):
        tool.main()


def test_fills_screened_only_after_the_cutoff_are_live_fills_too():
    assert cbp.would_fill_live("$20,000 in the auction minutes")
    assert cbp.would_fill_live("results due")
    assert cbp.would_fill_live("more than 30% under the 15:49 price (bad data)")
    assert not cbp.would_fill_live("market value $900M")  # known before the order
    assert not cbp.would_fill_live("not common stock (ETF)")


def _fill(symbol, **extra):
    return {"day": "2026-12-15", "symbol": symbol, "market_cap": 9e9, "official": 97.0,
            "adv": 2e8, "prev_close": 100.0, "cik": 77, **good_read(), **extra}  # fmt: skip


def test_settlement_reports_every_live_fill_and_unchecked_results(monkeypatch, tmp_path):
    tool = load_tool()
    monkeypatch.setattr(tool.time, "sleep", lambda s: None)
    state = cbp.new_state()
    thin = _fill("THIN", why="$20,000 in the auction minutes")
    small = _fill("SMALL", why="market value $900M")
    cbp.record(state, date(2026, 12, 15), [_fill("BIG"), _fill("NOCIK", cik=None)],
               [thin, small])  # fmt: skip
    nxt = date(2026, 12, 16)
    monkeypatch.setattr(tool, "close_and_next_open",
                        lambda symbol, day, key: (nxt, 97.0, 99.0))  # fmt: skip
    monkeypatch.setattr(tool.tool, "get_json", lambda url, host, headers: {})  # SEC: no record
    tool.settle_all(state, "key", AGENT)
    settled = {s["symbol"]: s for s in state["signals"] + state["screened"]
               if s.get("net") is not None}  # fmt: skip
    assert set(settled) == {"BIG", "NOCIK", "THIN"}  # not SMALL: screened before the order
    assert (
        settled["BIG"]["results_checked"] is False and settled["NOCIK"]["results_checked"] is False
    )
    page = cbp.report(state)
    assert "Results check not made" in page and "2 of 2" in page
    assert "Every order a limit-on-close would have filled (3, including the 1" in page


def test_a_failed_request_leaves_that_fill_for_the_next_run(monkeypatch):
    tool = load_tool()
    state = cbp.new_state()
    cbp.record(state, date(2026, 12, 15), [_fill("AAA"), _fill("BBB")], [])

    def close_and_next_open(symbol, day, key):
        if symbol == "AAA":
            raise tool.tool.FetchError("HTTP 502 from api.massive.com", 502)
        return date(2026, 12, 16), 97.0, 99.0

    monkeypatch.setattr(tool, "close_and_next_open", close_and_next_open)
    monkeypatch.setattr(tool, "results_check", lambda s, day, nxt, agent: False)
    tool.settle_all(state, "key", AGENT)
    nets = {s["symbol"]: s.get("net") for s in state["signals"]}
    assert nets["AAA"] is None and nets["BBB"] is not None


def test_the_tool_refuses_a_session_not_finished(monkeypatch):
    tool = load_tool()
    monkeypatch.setenv("SEC_USER_AGENT", AGENT)
    monkeypatch.setattr(tool.tool, "api_key", lambda: "key")
    monkeypatch.setattr(tool.tool, "latest_finished_session", lambda: date(2026, 12, 14))
    monkeypatch.setattr("sys.argv", ["x", "--day", "2026-12-15"])
    with pytest.raises(SystemExit, match="has not finished"):
        tool.main()


def test_an_early_close_is_skipped_not_read(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("KINN_PAPER_DIR", str(tmp_path))
    tool = load_tool()
    monkeypatch.setenv("SEC_USER_AGENT", AGENT)
    monkeypatch.setattr(tool.tool, "api_key", lambda: "key")
    monkeypatch.setattr(tool.tool, "latest_finished_session", lambda: date(2026, 12, 28))
    monkeypatch.setattr(tool, "window_to", lambda *a: (_ for _ in ()).throw(AssertionError))
    monkeypatch.setattr("sys.argv", ["x", "--day", "2026-12-24"])
    tool.main()
    assert "closes at 13:00" in capsys.readouterr().out


def test_caps_are_written_whole(tmp_path):
    tool = load_tool()
    caps = tool.Caps(tmp_path)
    caps.rows["BIG"] = {"asked": "2026-12-15", "cap": 9e9}
    caps.save()
    assert tool.Caps(tmp_path).rows["BIG"]["cap"] == 9e9
    assert not list(tmp_path.glob("*.tmp"))
