"""Rules that trade on every minute (decision 0023, addition 18): one session's bars, the
orders a rule's answers make, the costs, and whole runs on made-up minute bars."""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from kinn.costs.model import load as load_costs
from kinn.lab import minute, runner, store
from kinn.lab.check import check
from kinn.lab.engine import AT_CLOSE, EXIT_SIGNAL, STOP, TARGET, TIME, Costs
from kinn.lab.settings import parse
from tests.lab_fake import Stock, business_days, standard, walk

WINDOW = {"intraday": {"enabled": True, "read_at": "04:00", "exit_at": "04:10", "fill": "open"},
          "book": {"max_positions": 0}}  # fmt: skip


def one_stock(prices: list[float | None], rows: int = 40) -> minute.DayBars:
    """Bars for one stock from 04:00: a price a minute (None = no trade), open = the price,
    high 1% above, low 1% below, close = the price."""
    shape = (rows, 1)
    grid = {
        name: np.full(shape, np.nan, dtype=np.float32) for name in ("open", "high", "low", "close")
    }
    traded = np.zeros(shape, dtype=bool)
    last = np.nan
    for t, price in enumerate(prices):
        if price is not None:
            grid["open"][t], grid["high"][t], grid["low"][t] = price, price * 1.01, price * 0.99
            traded[t], last = True, price
        grid["close"][t] = last
    return minute.DayBars(grid["open"], grid["high"], grid["low"], grid["close"],
                          traded.astype(np.float32) * 100, traded)  # fmt: skip


def at(minutes: list[int], rows: int = 10) -> np.ndarray:
    out = np.zeros((rows, 1), dtype=bool)
    out[minutes] = True
    return out


def day_of(prices, enter, leave, settings=WINDOW, closed=9.0):
    return minute.simulate_day(one_stock(prices), at(enter), at(leave), parse(settings),
                               np.array([closed]))  # fmt: skip


def test_a_signal_is_filled_at_the_next_minutes_first_trade_and_sold_the_same_way():
    done = day_of([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20], enter=[1], leave=[4])
    assert done.entry_minute.tolist() == [242] and done.exit_minute.tolist() == [245]
    assert done.entry_price.tolist() == [12.0] and done.exit_price.tolist() == [15.0]
    assert done.reason.tolist() == [EXIT_SIGNAL] and (done.signals, done.peak) == (1, 1)


def test_a_stock_can_go_round_more_than_once_a_day():
    done = day_of([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21], enter=[0, 4], leave=[2, 6])
    assert done.entry_minute.tolist() == [241, 245] and done.exit_minute.tolist() == [243, 247]


def test_a_way_in_waits_two_minutes_for_a_trade_and_is_then_dropped():
    waited = day_of([10, None, 12, 13, 14, 15, 16, 17, 18, 19, 20], enter=[0], leave=[5])
    assert waited.entry_minute.tolist() == [242]
    dropped = day_of([10, None, None, 13, 14, 15, 16, 17, 18, 19, 20], enter=[0], leave=[5])
    assert dropped.stock.size == 0 and dropped.signals == 1


def test_everything_is_closed_at_the_end_of_the_window_and_nothing_opens_too_late():
    done = day_of([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21], enter=[1, 8, 9], leave=[])
    assert done.entry_minute.tolist() == [242] and done.exit_minute.tolist() == [250]
    assert done.exit_price.tolist() == [20.0] and done.reason.tolist() == [TIME]
    stuck = day_of([10, 11, 12], enter=[0], leave=[], closed=9.5)
    assert stuck.reason.tolist() == [AT_CLOSE] and stuck.exit_price.tolist() == [9.5]
    assert stuck.exit_minute.tolist() == [960]


def test_the_worst_price_a_stop_and_a_target():
    worst = {**WINDOW, "intraday": {**WINDOW["intraday"], "fill": "worst"}}
    done = day_of(
        [10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10], enter=[0], leave=[3], settings=worst
    )
    assert done.entry_price.tolist() == pytest.approx([10.1])
    assert done.exit_price.tolist() == pytest.approx([9.9])
    stopped = day_of([10, 10, 10, 9.5, 9, 9, 9, 9, 9, 9, 9], enter=[0], leave=[],
                     settings={**WINDOW, "exit": {"stop_loss": 0.04}})  # fmt: skip
    assert stopped.reason.tolist() == [STOP] and stopped.exit_minute.tolist() == [243]
    assert stopped.exit_price.tolist() == pytest.approx([9.5])  # opened beyond the stop
    target = day_of([10, 10, 10, 10.3, 10.6, 11, 11, 11, 11, 11, 11], enter=[0], leave=[],
                    settings={**WINDOW, "exit": {"take_profit": 0.05}})  # fmt: skip
    assert target.reason.tolist() == [TARGET] and target.exit_minute.tolist() == [244]
    assert target.exit_price.tolist() == pytest.approx([10.5]) and target.passive.tolist() == [True]


def test_a_short_sells_first_and_its_stop_is_above():
    short = {**WINDOW, "entry": {"side": "short"}, "exit": {"stop_loss": 0.03}}
    done = day_of(
        [10, 10, 10, 10.5, 11, 11, 11, 11, 11, 11, 11], enter=[0], leave=[], settings=short
    )
    assert done.reason.tolist() == [STOP] and done.exit_price.tolist() == pytest.approx([10.5])


def test_the_cap_takes_the_most_traded_stocks_first():
    bars = one_stock([10] * 11)
    names = ("open", "high", "low", "close", "volume", "traded")
    wide = minute.DayBars(*(np.repeat(getattr(bars, n), 3, axis=1) for n in names))
    enter = np.repeat(at([0]), 3, axis=1)
    settings = parse({**WINDOW, "book": {"max_positions": 2}})
    done = minute.simulate_day(wide, enter, np.zeros_like(enter), settings, np.full(3, 9.0),
                               np.array([1.0, 3.0, 2.0]))  # fmt: skip
    assert sorted(done.stock.tolist()) == [1, 2] and done.peak == 2


def test_many_orders_cost_what_one_at_a_time_costs():
    model = load_costs("ibkr_pro_tiered")
    one = Costs(model)
    rng = np.random.default_rng(5)
    price = np.round(rng.uniform(0.5, 400, 300), 2)
    shares = np.maximum(np.floor(2000 / price), 1)
    adv = np.where(rng.random(300) < 0.1, np.nan, rng.uniform(1e4, 5e8, 300))
    for sell in (False, True):
        side = "sell" if sell else "buy"
        ways = (
            (0, True, {"auction": False}),
            (0, False, {"auction": False, "slippage": False}),
            (1, True, {"auction": False, "passive": True}),
            (2, True, {"auction": True}),
        )
        for kind, spread, how in ways:
            kinds = np.full(300, kind, dtype=np.int8)
            fees, slip = minute.order_costs(model, sell=sell, price=price, shares=shares, adv=adv,
                                            kind=kinds, spread=spread)  # fmt: skip
            each = [one.side(side=side, price=float(p), value=float(p * s), adv=float(a), **how)
                    for p, s, a in zip(price, shares, adv, strict=True)]  # fmt: skip
            assert fees == pytest.approx([e[0] for e in each], rel=1e-9)
            assert slip == pytest.approx([e[1] for e in each], rel=1e-9, abs=1e-12)


# -- whole runs ------------------------------------------------------------------------------
DAYS = [date(2015, 2, 3), date(2015, 3, 10)]
CODE = '''"""Buy above the level, sell below it."""

SETTINGS = {
    "intraday": {"enabled": True, "read_at": "04:00", "exit_at": "04:20", "fill": "open"},
    "book": {"max_positions": 0},
    "params": {"level": 10.5},
}


def minute_signal(day):
    above = day.close > day.params["level"]
    return above & ~above.shift(1, fill_value=False), ~above & above.shift(1, fill_value=False)
'''
PERIOD = {"period": "custom", "start": "2015-01-02", "end": "2015-09-30",
          "universe": {"min_market_cap": 1e6}}  # fmt: skip
PATH = [10, 10.2, 10.6, 10.8, 11.0, 10.9, 10.4, 10.2, 10.7, 10.9, 11.2, 11.1, 11.0, 11.3]


@pytest.fixture
def fake(tmp_path):
    days = business_days()
    fake = standard()
    fake.__init__([*fake.stocks, Stock("MIN", walk(len(days), 10.0, 0.0, seed=7, noise=0.001),
                                       volume=2e6)], days)  # fmt: skip
    bars = {(day, "MIN"): [(240 + t, p, p * 1.001, p * 0.999, p, 1_000) for t, p in enumerate(PATH)]
            for day in DAYS}  # fmt: skip
    folder = tmp_path / "minute"
    folder.mkdir()
    fake.write_minutes(folder, bars)
    return fake


def go(root, fake, code=CODE, settings=PERIOD):
    store.save_algorithm(root, "level", code)
    run_dir = store.new_run(root, "level", code, settings)
    runner.run(run_dir, open_store=lambda: fake)
    return run_dir


def test_one_sessions_bars_are_read_in_the_stocks_order_and_the_close_carried_forward(fake):
    bars = minute.read_day(fake.minute_paths[DAYS[0]], ["UPP", "MIN"], 20)
    assert (
        not bars.traded[:, 0].any() and bars.traded[:14, 1].all() and not bars.traded[14:, 1].any()
    )
    assert bars.close[:14, 1].tolist() == pytest.approx(PATH)
    assert bars.close[19, 1] == pytest.approx(PATH[-1]) and np.isnan(bars.open[19, 1])
    assert np.isnan(bars.close[:, 0]).all() and bars.volume[19, 1] == 0


def test_a_minute_rule_trades_twice_a_session_and_is_out_by_the_end(tmp_path, fake):
    run_dir = go(tmp_path / "lab", fake)
    status = store.status(run_dir)
    assert status["state"] == "complete", status.get("error")
    trades = pd.read_parquet(run_dir / "trades.parquet")
    assert sorted(set(trades["entry_date"].dt.date)) == DAYS and set(trades["ticker"]) == {"MIN"}
    first = trades[trades["entry_date"].dt.date == DAYS[0]].sort_values("entry_time")
    assert first["entry_time"].tolist() == ["04:03", "04:09"]
    assert first["exit_time"].tolist() == ["04:07", "16:00"]
    assert first["reason"].tolist() == ["exit signal", "the close"]
    assert first["entry_price"].tolist() == pytest.approx([10.8, 10.9])
    assert first["exit_price"].iloc[0] == pytest.approx(10.2)
    assert (trades["net"] < trades["gross"]).all() and (trades["net_2x"] < trades["net"]).all()
    summary = json.loads((run_dir / "summary.json").read_text())
    assert summary["intraday"]["by_minute"] and summary["intraday"]["entered"] == 4
    assert summary["lookahead"]["passed"] and summary["lookahead"]["checked"]
    book = pd.read_parquet(run_dir / "book.parquet")
    assert book["pnl"].sum() == pytest.approx(trades["profit"].sum())


def test_a_parameter_changes_the_trades_and_a_peek_at_later_minutes_is_flagged(tmp_path, fake):
    run_dir = go(tmp_path / "lab", fake, settings={**PERIOD, "params": {"level": 50}})
    assert json.loads((run_dir / "summary.json").read_text())["trades"] == 0
    peek = CODE.replace("above = day.close >", "above = day.close.shift(-2) >")
    run_dir = go(tmp_path / "lab", fake, code=peek)
    look = json.loads((run_dir / "lookahead.json").read_text())
    assert not look["passed"] and "cut off at 04:10" in look["detail"]


@pytest.mark.parametrize(
    ("change", "word"),
    [
        (lambda c: c.replace("day.close >", "day.nope >"), "day has no field 'nope'"),
        (lambda c: c.replace('"enabled": True', '"enabled": False'), "turn on Intraday"),
        (lambda c: c.replace("return above", "return 1, above"), "two tables"),
        (lambda c: c + "\n\ndef signal(data):\n    return data.close > 0\n", "Keep one"),
        (lambda c: c.replace("day.close >", "day.close.undefined() >"), "line 11"),
    ],
)
def test_mistakes_in_a_minute_rule_are_named(tmp_path, fake, change, word):
    run_dir = go(tmp_path / "lab", fake, code=change(CODE))
    assert word in store.status(run_dir)["error"]


def test_the_code_check_knows_a_minute_rule():
    assert check(CODE) == []
    both = CODE + "\n\ndef signal(data):\n    return data.close > 0\n"
    assert [f.message for f in check(both)] == ["Keep one of signal(data) and minute_signal(day)."]
    assert "minute_signal(day)" in check("x = 1\n")[0].message
