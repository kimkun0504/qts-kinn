"""Rules read and traded inside one day (decision 0023, addition 16): the settings, the
snapshot of the trades before the read time, the fills and whole runs on made-up minute bars."""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from kinn.costs.model import load as load_costs
from kinn.lab import intraday, runner, store
from kinn.lab.engine import AT_CLOSE, AT_OPEN, STOP, TARGET, TIME, Costs
from kinn.lab.settings import SettingsError, parse, sweep_settings
from tests.lab_fake import Stock, business_days, standard, walk

SHORT = {"intraday": {"enabled": True, "read_at": "09:28", "exit_at": "09:38"},
         "entry": {"side": "short"}}  # fmt: skip


def bars(rows: list[tuple]) -> intraday.Bars:
    """Bars from rows of (minute, open, high, low, close)."""
    minute, *prices = (np.array(column) for column in zip(*rows, strict=True))
    return intraday.Bars(0, 0, minute.astype(np.int16), *(p.astype(np.float32) for p in prices))


def made(rows, settings, **prices):
    costs = Costs(load_costs("ibkr_pro_tiered"))
    prices = {"opened": 10.0, "closed": 9.0, "adv": 5e6, "priority": 1.0, **prices}
    return intraday.trade(bars(rows), parse(settings), costs, **prices)


# -- settings -------------------------------------------------------------------------------
def test_times_are_read_and_written_back_the_same_way():
    found = parse({"intraday": {"enabled": True, "read_at": "9:28", "exit_at": "16:00"}})
    assert (found.intraday.read_at, found.intraday.read_minute) == ("09:28", 568)
    assert (found.intraday.exit_at, found.intraday.exit_minute) == ("close", 960)
    assert parse(None).intraday.enabled is False


@pytest.mark.parametrize(
    ("patch", "word"),
    [
        ({"intraday": {"read_at": "16:30"}}, "before 16:00"),
        ({"intraday": {"read_at": "half nine"}}, "HH:MM"),
        ({"intraday": {"read_at": "10:00", "exit_at": "open"}}, "before 09:30"),
        ({"intraday": {"read_at": "09:28", "exit_at": "09:00"}}, "after read_at"),
        ({"intraday": {"fill": "best"}}, "worst"),
        ({"intraday": {"enabled": True}, "entry": {"mode": "rank"}}, "signal"),
        ({"intraday": {"enabled": True}, "entry": {"mode": "rank", "side": "both"}}, "signal"),
        ({"intraday": {"minutes": 3}}, "unknown intraday"),
        ({"params": {"Min": 1}}, "not a name"),
        ({"params": {"min_move": "a lot"}}, "must be a number"),
        ({"params": [0.2]}, "object of numbers"),
    ],
)
def test_bad_intraday_settings_are_named(patch, word):
    with pytest.raises(SettingsError, match=word):
        parse(patch)


def test_params_from_the_code_are_overridden_by_the_page():
    found = parse({"params": {"min_move": 0.3}}, {"params": {"min_move": 0.2, "min_dollars": 5e4}})
    assert found.params == {"min_move": 0.3, "min_dollars": 5e4}


def test_an_intraday_rule_sweeps_only_what_needs_no_new_signals():
    assert len(sweep_settings(SHORT, None, {"field": "exit.take_profit", "values": [0.03, 0.05]}))
    with pytest.raises(SettingsError, match="intraday rule can sweep"):
        sweep_settings(SHORT, None, {"field": "exit.hold_days", "values": [1, 2]})


# -- one trade --------------------------------------------------------------------------------
FADE = [(568, 12.1, 12.2, 12.0, 12.1), (569, 12.1, 12.3, 12.1, 12.2), (570, 12.4, 12.5, 11.9, 12.0),
        (571, 12.0, 12.0, 11.5, 11.6), (575, 11.6, 11.8, 11.6, 11.7), (578, 11.9, 12.4, 12.0, 12.3),
        (600, 11.0, 11.0, 10.6, 10.8)]  # fmt: skip


def test_a_short_gets_the_low_of_its_minute_and_pays_the_high_at_the_exit_time():
    trade = made(FADE, SHORT)
    assert (trade.entry_price, trade.exit_price, trade.reason) == (12.0, pytest.approx(12.4), TIME)
    assert (trade.entry_minute, trade.exit_minute, trade.short) == (568, 578, True)
    assert trade.gross == pytest.approx(1 - 12.4 / 12.0)
    assert trade.net < trade.gross and trade.net == trade.net_2x  # the worst price has no spread
    assert trade.borrow == 0


def test_the_last_trade_fill_adds_the_spread():
    trade = made(FADE, {**SHORT, "intraday": {**SHORT["intraday"], "fill": "last"}})
    assert (trade.entry_price, trade.exit_price) == (pytest.approx(12.1), pytest.approx(12.3))
    assert trade.net_2x < trade.net < trade.gross


def test_a_target_fills_at_its_price_when_a_minute_trades_through_it():
    trade = made(FADE, {**SHORT, "exit": {"take_profit": 0.03}})
    assert (trade.reason, trade.exit_minute) == (TARGET, 571)
    assert trade.exit_price == pytest.approx(12.0 * 0.97)
    untouched = made(FADE, {**SHORT, "exit": {"take_profit": 0.05}})
    assert untouched.reason == TIME  # 11.5 is above 11.40: not traded through


def test_a_minute_that_reaches_the_stop_and_the_target_is_the_stop():
    trade = made(FADE, {**SHORT, "exit": {"take_profit": 0.005, "stop_loss": 0.04}})
    assert (trade.reason, trade.exit_minute) == (STOP, 570)
    assert trade.exit_price == pytest.approx(12.5)  # the high of the minute, not the stop level
    kind = {**SHORT["intraday"], "fill": "last"}
    trade = made(FADE, {**SHORT, "intraday": kind, "exit": {"stop_loss": 0.02}})
    assert trade.exit_price == pytest.approx(12.4)  # opened beyond the stop: filled at the open


def test_the_auctions_use_the_official_prices():
    at_open = made(FADE, {**SHORT, "intraday": {**SHORT["intraday"], "exit_at": "open"}})
    assert (at_open.reason, at_open.exit_price, at_open.exit_minute) == (AT_OPEN, 10.0, 570)
    at_close = made(FADE, {**SHORT, "intraday": {**SHORT["intraday"], "exit_at": "close"}})
    assert (at_close.reason, at_close.exit_price, at_close.exit_minute) == (AT_CLOSE, 9.0, 960)
    never_trades_again = made(FADE[:3], SHORT)
    assert never_trades_again.reason == AT_CLOSE


def test_a_purchase_is_the_mirror():
    long = {"intraday": SHORT["intraday"], "exit": {"take_profit": 0.03, "stop_loss": 0.03}}
    trade = made(FADE, long)
    assert trade.entry_price == pytest.approx(12.2) and not trade.short
    assert (trade.reason, trade.exit_price) == (STOP, pytest.approx(11.5))
    assert trade.gross == pytest.approx(11.5 / 12.2 - 1)


def test_no_price_is_no_trade():
    assert made(FADE, {**SHORT, "intraday": {**SHORT["intraday"], "exit_at": "open"}},
                opened=float("nan")) is None  # fmt: skip


# -- whole runs ------------------------------------------------------------------------------
JUMPS = [date(2015, 2, 3), date(2015, 3, 10), date(2015, 5, 5)]
CODE = '''"""Short a stock that is up before the open."""

SETTINGS = {
    "intraday": {"enabled": True, "read_at": "09:28", "exit_at": "09:38"},
    "entry": {"side": "short"},
    "params": {"min_move": 0.2, "min_dollars": 50_000},
}


def signal(data):
    enough = data.dollars_so_far >= data.params["min_dollars"]
    return (data.move >= data.params["min_move"]) & enough
'''
PERIOD = {"period": "custom", "start": "2015-01-02", "end": "2015-09-30",
          "universe": {"min_market_cap": 1e6}}  # fmt: skip


@pytest.fixture
def fake(tmp_path):
    days = business_days()
    close = walk(len(days), 10.0, 0.0, seed=7, noise=0.001)
    fake = standard()
    fake.__init__([*fake.stocks, Stock("JMP", close, volume=2e6)], days)
    minutes = {}
    for day in JUMPS:
        before = float(close[days.index(day) - 1])
        up = before * 1.3
        minutes[(day, "JMP")] = [
            (500, up, up, up, up, 20_000), (567, up, up * 1.01, up, up, 20_000),
            (568, up, up, up * 0.99, up, 5_000), (570, up, up, up * 0.96, up * 0.97, 50_000),
            (575, up * 0.97, up * 0.98, up * 0.95, up * 0.96, 30_000),
            (578, up * 0.96, up * 0.97, up * 0.95, up * 0.96, 30_000),
        ]  # fmt: skip
        minutes[(day, "UPP")] = [(500, 50.0, 50.0, 50.0, 50.0, 10_000),
                                 (568, 50.0, 50.0, 50.0, 50.0, 10_000)]  # fmt: skip
    folder = tmp_path / "minute"
    folder.mkdir()
    fake.write_minutes(folder, minutes)
    return fake


def go(root, fake, code=CODE, settings=PERIOD, sweep=None):
    store.save_algorithm(root, "fade", code)
    run_dir = store.new_run(root, "fade", code, settings, sweep)
    runner.run(run_dir, open_store=lambda: fake)
    return run_dir


def test_a_run_shorts_each_jump_at_the_read_time_and_is_out_by_the_exit_time(tmp_path, fake):
    run_dir = go(tmp_path / "lab", fake)
    status = store.status(run_dir)
    assert status["state"] == "complete", status.get("error")
    trades = pd.read_parquet(run_dir / "trades.parquet")
    assert sorted(trades["entry_date"].dt.date) == JUMPS and set(trades["ticker"]) == {"JMP"}
    assert set(trades["entry_time"]) == {"09:28"} and set(trades["exit_time"]) == {"09:38"}
    assert (trades["entry_date"] == trades["exit_date"]).all() and set(trades["side"]) == {"short"}
    assert set(trades["reason"]) == {"time"}
    assert trades["gross"].to_numpy() == pytest.approx(1 - 0.97 / 0.99, rel=1e-4)
    summary = json.loads((run_dir / "summary.json").read_text())
    assert summary["intraday"]["signals"] == 3 and summary["intraday"]["entered"] == 3
    assert summary["lookahead"]["passed"] and summary["settings"]["params"]["min_move"] == 0.2
    assert not (run_dir / "luck.json").exists()


def test_a_parameter_changed_on_the_page_changes_the_signals(tmp_path, fake):
    run_dir = go(tmp_path / "lab", fake, settings={**PERIOD, "params": {"min_move": 0.5}})
    assert json.loads((run_dir / "summary.json").read_text())["trades"] == 0


def test_a_dip_order_and_its_sweep(tmp_path, fake):
    run_dir = go(tmp_path / "lab", fake, settings={**PERIOD, "exit": {"take_profit": 0.02}},
                 sweep={"field": "exit.take_profit", "values": [0.02, 0.2]})  # fmt: skip
    trades = pd.read_parquet(run_dir / "trades.parquet")
    assert set(trades["reason"]) == {"target"} and set(trades["exit_time"]) == {"09:30"}
    assert trades["gross"].to_numpy() == pytest.approx(0.02)
    rows = json.loads((run_dir / "sweep.json").read_text())["rows"]
    assert rows[0]["mean_net"] > rows[1]["mean_net"]


def test_daily_fields_are_yesterdays_in_an_intraday_rule(tmp_path, fake):
    yesterday = CODE.replace(
        "    return (",
        "    same = (data.close['JMP'] - data.prev_close['JMP']).abs().max()\n"
        "    assert same < 1e-4, same\n"
        "    return (",
    )
    run_dir = go(tmp_path / "lab", fake, code=yesterday)
    assert store.status(run_dir)["state"] == "complete", store.status(run_dir).get("error")
    daily = "def signal(data):\n    return data.move > 0.2\n"
    run_dir = go(tmp_path / "lab", fake, code=daily)
    error = store.status(run_dir)["error"]
    assert "read inside the day" in error and "Intraday" in error


def test_the_snapshot_is_made_once_and_holds_the_trades_before_the_read_time(tmp_path, fake):
    cache = tmp_path / "cache"
    paths = intraday.snapshots(fake, cache, 568, date(2015, 2, 1), date(2015, 2, 28))
    table = pd.read_parquet(paths[0])
    row = table[(table["symbol"] == "JMP")].iloc[0]
    assert row["dollars"] == pytest.approx(2 * 20_000 * row["price"])  # 08:20 and 09:27 only
    assert np.isnan(row["opened"]) and row["high"] == pytest.approx(row["price"] * 1.01)
    made_at = paths[0].stat().st_mtime_ns
    again = intraday.snapshots(fake, cache, 568, date(2015, 2, 1), date(2015, 2, 28))
    assert again == paths and paths[0].stat().st_mtime_ns == made_at
    later = intraday.snapshots(fake, cache, 580, date(2015, 2, 1), date(2015, 2, 28))
    opened = pd.read_parquet(later[0])
    assert opened[opened["symbol"] == "JMP"]["opened"].iloc[0] == pytest.approx(row["price"])


def test_several_months_are_read_side_by_side(tmp_path, fake):
    paths = intraday.snapshots(fake, tmp_path / "cache", 568, date(2015, 1, 5), date(2015, 6, 30))
    assert [p.name for p in paths] == ["2015-02.parquet", "2015-03.parquet", "2015-05.parquet"]
    assert all(len(pd.read_parquet(p)) == 2 for p in paths)
    assert not list((tmp_path / "cache").rglob("*.tmp"))


def test_only_the_latest_read_times_are_kept(tmp_path, fake, monkeypatch):
    monkeypatch.setattr(intraday, "KEEP_TIMES", 2)
    cache = tmp_path / "cache"
    for minute in (560, 565, 568):
        intraday.snapshots(fake, cache, minute, date(2015, 2, 1), date(2015, 2, 28))
    kept = sorted(p.name for p in (cache / "intraday" / "fake-bars").iterdir())
    assert kept == ["t565", "t568"]
