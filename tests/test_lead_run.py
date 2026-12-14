import importlib.util
import json
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from kinn import after_hours_paper as ahp
from kinn import lead_run as lr

HOLDOUT_TOOL = (
    Path(__file__).resolve().parents[1] / "tools" / "owner" / "download_edgar_times_holdout.py"
)


def research_weekly(values, weeks):
    """research/claude/swing_earnings.py, weekly(), copied line for line."""
    from collections import defaultdict

    sums = defaultdict(lambda: [0.0, 0])
    for v, w in zip(values, weeks, strict=True):
        sums[w][0] += v
        sums[w][1] += 1
    means = np.array([s / n for s, n in sums.values()])
    if len(means) < 3:
        return 0.0, 0.0, len(means)
    return means.mean(), means.mean() / (means.std(ddof=1) / len(means) ** 0.5), len(means)


def test_weekly_is_the_research_weekly():
    rng = np.random.default_rng(3)
    values = rng.normal(0.01, 0.05, 300)
    weeks = rng.integers(0, 80, 300)
    assert lr.weekly(values, weeks) == pytest.approx(research_weekly(values, weeks))


SESSIONS = [date(2024, 3, 7), date(2024, 3, 8), date(2024, 3, 11)]  # Thu, Fri, Mon


def test_results_due_is_noon_to_the_next_open():
    numbers = {1: {101}, 2: {202}, 3: {303}, 4: {404}, 5: {505}}
    filings = [
        (1, date(2024, 3, 8), 719),  # 11:59 Friday: not due that night
        (2, date(2024, 3, 8), 960),  # after the close Friday
        (3, date(2024, 3, 10), 600),  # Sunday: the night of Friday
        (4, date(2024, 3, 11), 420),  # 07:00 Monday: the night of Friday
        (5, date(2024, 3, 11), 570),  # 09:30 Monday: Monday's own session
        (9, date(2024, 3, 8), 960),  # an unknown filer
    ]
    due = lr.results_due(filings, numbers, SESSIONS)
    friday = date(2024, 3, 8)
    assert due == {(202, friday), (303, friday), (404, friday)}


def test_after_close_keeps_the_first_minute_from_16_00_to_18_30():
    numbers = {1: {101}, 2: {202}}
    filings = [(1, date(2024, 3, 7), 1000), (1, date(2024, 3, 7), 975),
               (1, date(2024, 3, 7), 959), (2, date(2024, 3, 7), 1111),
               (2, date(2024, 3, 9), 1000)]  # fmt: skip
    assert lr.after_close(filings, numbers, SESSIONS) == {(101, date(2024, 3, 7)): 975}


def test_accepted_is_new_york_time():
    assert lr.accepted_at("2024-03-07T21:05:30.000Z") == (date(2024, 3, 7), 16 * 60 + 5)
    assert lr.accepted_at("2024-07-01T13:00:00.000Z") == (date(2024, 7, 1), 9 * 60)
    assert lr.accepted_at(None) is None and lr.accepted_at("junk") is None


def test_twelve_month_windows():
    w = lr.windows(date(2023, 11, 9), date(2026, 11, 5))
    assert w[0] == (date(2023, 11, 9), date(2024, 11, 8))
    assert w[-1] == (date(2025, 11, 9), date(2026, 11, 5)) and len(w) == 3


def trades(nets, start=date(2024, 1, 2), extra=0.004):
    from datetime import timedelta

    return [{"day": start + timedelta(days=7 * i), "net": n, "net_2x": n - extra}
            for i, n in enumerate(nets)]  # fmt: skip


BAR = {"trades": 50, "mean": 0.005, "weekly_t": 2.5, "years_positive": 2}


def test_verdict_thin_pass_fail_and_fragile():
    end = date(2026, 12, 31)
    assert lr.summarize(trades([0.02] * 10), BAR, date(2024, 1, 1), end)["verdict"] == "too thin"
    rng = np.random.default_rng(1)
    good = lr.summarize(trades(list(0.02 + rng.normal(0, 0.01, 150))), BAR, date(2024, 1, 1), end)
    assert good["verdict"] == "pass" and not good.get("fragile")
    bad = lr.summarize(trades(list(rng.normal(0, 0.01, 150))), BAR, date(2024, 1, 1), end)
    assert bad["verdict"] == "fail"
    thin_edge = lr.summarize(trades(list(0.0055 + rng.normal(0, 0.0005, 150)), extra=0.01), BAR,
                             date(2024, 1, 1), end)  # fmt: skip
    assert thin_edge["verdict"] == "pass" and thin_edge["fragile"]


def panel_row(**kw):
    row = {"symbol": "AAA", "permaticker": 7, "mcap": 5e9, "adv": 5e7, "close": 97.0,
           "prev_close": 100.0, "open_next": 99.0, "prev_close_next": 97.0,
           "next_date": date(2024, 3, 8)}  # fmt: skip
    return {**row, **kw}


def bar(minute, close, volume=1000.0, spread=0.001):
    return ahp.MinuteBar(minute, close * (1 + spread), close * (1 - spread), close, volume)


def test_closing_bids_day_trades_the_rule_and_skips_results_nights():
    day = date(2024, 3, 7)
    bars = {"AAA": [bar(944, 99.5), bar(949, 99.5), bar(960, 97.0, 10_000, 0.01)]}
    rule = {"depth": 0.02, "floor": 0.30}
    [t] = lr.closing_bids_day(day, [panel_row()], bars, set(), rule)
    assert t["gross"] == pytest.approx(99.0 / 97.0 - 1)
    cost = 2 * 0.0005 + 2 * max(0.000175, 0.0035 / 97.0)
    assert t["net"] == pytest.approx(t["gross"] - cost)
    assert t["net_2x"] == pytest.approx(t["gross"] - cost - 2 * 0.0005)
    assert lr.closing_bids_day(day, [panel_row()], bars, {(7, day)}, rule) == []
    assert lr.closing_bids_day(day, [panel_row(close=97.6)], bars, set(), rule) == []


def test_premarket_fade_day_shorts_to_the_close():
    day = date(2024, 3, 7)
    row = panel_row(mcap=1e8, adv=5e5, close=3.0, prev_close=2.0)
    bars = {"AAA": [bar(500, 3.2, 20_000), bar(568, 3.3, 2000), bar(700, 3.0)]}
    [t] = lr.premarket_fade_day(day, [row], {"AAA": (3.2, 64_000.0)}, bars, {"move": 0.5})
    entry = 3.3 * 0.999
    assert t["gross"] == pytest.approx(1 - 3.0 / entry)
    assert t["net"] == pytest.approx(t["gross"] - 2 * min(0.01, 0.0035 / entry) - 0.0025)
    small_move = {"AAA": [bar(500, 2.9, 20_000), bar(568, 3.3, 2000)]}
    assert lr.premarket_fade_day(day, [row], {"AAA": (2.9, 1)}, small_move, {"move": 0.5}) == []


def test_after_hours_long_day_buys_the_minute_high():
    day = date(2024, 3, 7)
    row = panel_row(mcap=8e8, adv=5e6, open_next=21.0, prev_close_next=20.0)
    bars = {"AAA": [bar(959, 20.0), bar(990, 21.8, 5000), bar(996, 21.7, 400)]}
    rule = {"min_dollars": 50_000, "min_price": 1.0, "rise_min": 0.05, "rise_max": 0.15}
    [t] = lr.after_hours_long_day(day, [row], {(7, day): 965}, bars, rule)
    paid = 21.7 * 1.001
    assert t["gross"] == pytest.approx(21.0 / 20.0 * 20.0 / paid - 1)
    assert t["net"] == pytest.approx(t["gross"] - 0.0010 - 2 * max(0.000175, 0.0035 / paid))
    assert (t["reading_minute"], t["entry_minute"], t["next_day"]) == (995, 996, date(2024, 3, 8))
    assert lr.after_hours_long_day(day, [row], {}, bars, rule) == []


def test_the_holdout_download_keeps_results_8ks_from_the_seal_on(tmp_path):
    spec = importlib.util.spec_from_file_location("download_holdout", HOLDOUT_TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    names = ("accessionNumber", "filingDate", "acceptanceDateTime", "form", "items")
    filings = [
        ("a-1", "2023-11-08", "2023-11-08T21:05:11.000Z", "8-K", "2.02,9.01"),  # before
        ("a-2", "2023-11-09", "2023-11-09T21:00:00.000Z", "8-K", "2.02"),
        ("a-3", "2025-02-03", "2025-02-03T21:00:00.000Z", "8-K", "5.02"),  # not results
        ("a-4", "2025-02-04", "2025-02-04T21:00:00.000Z", "8-K/A", "2.02"),  # amendment
        ("a-5", "2026-05-06", "2026-05-06T20:10:00.000Z", "8-K", "7.01,2.02"),
    ]
    document = {"filings": {"recent": {n: [f[i] for f in filings] for i, n in enumerate(names)}}}
    archive = tmp_path / "submissions.zip"
    with zipfile.ZipFile(archive, "w") as bulk:
        bulk.writestr("CIK0000001234.json", json.dumps(document))
    kept = list(tool.results(tool.base.extract(archive, tool.base.FORMS, tool.after_seal)))
    assert [r["accession"] for r in kept] == ["a-2", "a-5"]
    assert all(lr.is_results(r) for r in kept)


def test_minute_bars_read_a_session_file_without_warnings(tmp_path):
    import warnings

    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "2024-03-07.parquet"
    pq.write_table(
        pa.table({"symbol": ["AAA", "AAA", "BBB", "AAA"], "minute_et": [949, 940, 949, 1000],
                  "high": [2.0, 1.5, 9.0, 3.0], "low": [1.0, 1.0, 8.0, 2.0],
                  "close": [1.5, 1.2, 8.5, 2.5], "volume": [10.0, 20.0, 30.0, 40.0]}),
        path,
    )  # fmt: skip
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        bars = lr.minute_bars(path, ["AAA"], 900, 965)
    assert [b.minute for b in bars["AAA"]] == [940, 949] and "BBB" not in bars
    assert bars["AAA"][1] == ahp.MinuteBar(949, 2.0, 1.0, 1.5, 10.0)


def test_a_config_the_shared_screens_would_override_is_refused():
    lr.check_rule({"type": "closing_bids", "depth": 0.02, "floor": 0.3, "cap_min": 2e9,
                   "min_auction": 50_000})  # fmt: skip
    with pytest.raises(lr.RuleMismatch, match="min_auction"):
        lr.check_rule({"type": "closing_bids", "min_auction": 10_000})
    with pytest.raises(lr.RuleMismatch, match="move"):
        lr.check_rule({"type": "premarket_fade", "move": 0.4})
    lr.check_rule({"type": "after_hours_long", "rise_min": 0.03})  # reads its own values


class _Store:
    def __init__(self, after):
        self.after = after

    def sessions(self, start, end):
        return [d for d in self.after if start <= d <= end]


class _Settings:
    def __init__(self, data_dir):
        self.data_dir = data_dir


def test_a_holdout_run_needs_the_session_after_it_and_filings_to_it(tmp_path):
    end, nxt = date(2026, 11, 5), date(2026, 11, 6)
    rule = {"type": "after_hours_long"}
    with pytest.raises(lr.NotReached, match="session after"):
        lr.check_reach(_Store([]), _Settings(tmp_path), rule, end)
    with pytest.raises(lr.NotReached, match="cannot be read"):
        lr.check_reach(_Store([nxt]), _Settings(tmp_path), rule, end)
    manifest = tmp_path / lr.HOLDOUT_SEC_MANIFEST
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"last_filed": "2026-11-05"}))
    with pytest.raises(lr.NotReached, match="must reach 2026-11-06"):
        lr.check_reach(_Store([nxt]), _Settings(tmp_path), rule, end)
    manifest.write_text(json.dumps({"last_filed": "2026-11-06"}))
    assert lr.check_reach(_Store([nxt]), _Settings(tmp_path), rule, end) == nxt
    # premarket fade reads no filings; a period before the seal reads the research's file
    assert lr.check_reach(_Store([nxt]), _Settings(tmp_path / "x"), {"type": "premarket_fade"},
                          end) == nxt  # fmt: skip
    old = date(2022, 12, 30)
    assert lr.check_reach(_Store([date(2023, 1, 3)]), _Settings(tmp_path / "x"), rule, old)


def test_the_long_return_is_anchored_on_the_reading_base_as_the_research():
    """The research and the frozen rule measure from ``base``, the close of the 16:00 bar,
    which can differ from the official close (FILLS.md, "A note on the rule's base price").
    Pinned here so a change to it is a deliberate one: a new rule, a new trial."""
    day = date(2024, 3, 7)
    row = panel_row(mcap=8e8, adv=5e6, open_next=22.0, prev_close_next=20.0)
    bars = {"AAA": [bar(960, 20.6), bar(990, 21.8, 5000), bar(996, 22.0, 400)]}
    rule = {"min_dollars": 50_000, "min_price": 1.0, "rise_min": 0.05, "rise_max": 0.15}
    [t] = lr.after_hours_long_day(day, [row], {(7, day): 965}, bars, rule)
    paid = 22.0 * 1.001
    assert t["base"] == 20.6
    assert t["gross"] == pytest.approx(22.0 / 20.0 * 20.6 / paid - 1)


def test_lead_metrics_have_their_own_schema_and_the_target():
    out = lr.summarize([], {"trades": 1, "mean": 0.0, "weekly_t": 0.0, "years_positive": 0},
                       date(2024, 1, 1), date(2024, 12, 31))  # fmt: skip
    assert out["schema"] == "lead-metrics-1" and out["target_2x"] == 0.01
    assert out["verdict"] == "too thin" and "meets_0017_target" not in out
