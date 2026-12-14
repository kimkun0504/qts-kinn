"""The Workbench reads lead runs (``kinn lead``): returns a trade against a frozen bar, no account.

They have no Sharpe, drawdown, notional or equity series, and once the first ones were in the run
store the runs list, the run page and a strategy page that named one failed. Built here in the
shape ``kinn.lead_run`` writes.
"""

import json
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from apps.workbench import api, record

RUN = "20261214T145624Z_human_after_hours_99bfb36e"


def _side(mean: float) -> dict:
    return {
        "trades": 4, "mean_return": mean, "median": 0.018, "weekly_t": 3.5, "weeks": 3,
        "wins": 0.75, "worst": -0.2, "best": 0.2, "years_positive": 1,
        "years": [{"from": "2023-11-09", "to": "2024-11-08", "trades": 4, "mean": mean}],
    }  # fmt: skip


@pytest.fixture
def world(tmp_path):
    runs = tmp_path / "runs"
    run_dir = runs / RUN
    run_dir.mkdir(parents=True)
    manifest = {
        "schema": "manifest-1", "run_id": RUN, "kind": "lead", "strategy": "ahead",
        "family": "ahead", "config": "holdout", "config_hash": "99bfb36e",
        "resolved_config": {"period": {"start": "2023-11-09", "end": "2024-11-08"}},
        "cost_calibration": "ibkr_pro_tiered",
        "git": {"commit": "5ac489210cc28e11", "branch": "b", "dirty": False},
        "scratch": False, "agent": "human", "data_build_id": "x",
        "period": {"start": "2023-11-09", "end": "2024-11-08"}, "holdout": True,
        "started_at": "2026-12-14T14:56:24+00:00", "status": "complete",
    }  # fmt: skip
    (run_dir / "manifest.json").write_text(json.dumps(manifest))
    metrics = {
        "schema": "metrics-1", "trades": 4, "slippage_1x": _side(0.02),
        "slippage_2x": _side(0.019), "verdict": "pass", "meets_0017_target": True,
        "bar": {"trades": 2, "mean": 0.005, "weekly_t": 2.5, "years_positive": 1},
    }  # fmt: skip
    (run_dir / "metrics.json").write_text(json.dumps(metrics))
    days = [date(2024, 1, d) for d in (2, 3, 4, 5)]
    pq.write_table(
        pa.table(
            {
                "day": days,
                "symbol": ["AAA", "BBB", "CCC", "DDD"],
                "net": [0.05, -0.01, 0.02, 0.02],
                "net_2x": [0.049, -0.011, 0.019, 0.019],
                "paid": [10.0, 20.0, 30.0, 40.0],
            }
        ),  # fmt: skip
        run_dir / "trades.parquet",
    )
    strategies = tmp_path / "strategies"
    (strategies / "ahead").mkdir(parents=True)
    (strategies / "ahead" / "strategy.yaml").write_text(
        "name: ahead\nrecord:\n  title: Ahead\n  verdict: passed_holdout\n"
        "  periods:\n    - {key: holdout, config: holdout, label: Holdout}\n"
    )
    return runs, strategies


def test_the_runs_list_shows_a_lead_run_without_dollar_figures(world):
    runs, _ = world
    [row] = api.list_runs(runs)
    assert row["kind"] == "lead" and row["trades"] == 4
    assert row["net_1x"] == 0.02 and row["net_2x"] == 0.019 and row["t_stat_2x"] == 3.5
    assert row["sharpe"] is None and row["total_net"] is None and row["targets"] is None


def test_a_lead_run_opens_with_a_histogram_of_its_returns(world):
    runs, _ = world
    detail = api.run_detail(runs, RUN)
    assert detail["metrics"]["verdict"] == "pass" and "targets" not in detail
    assert "histogram" not in detail  # under five trades there is no distribution
    path = runs / RUN / "trades.parquet"
    table = pq.read_table(path)
    pq.write_table(pa.concat_tables([table, table]), path)  # eight trades
    detail = api.run_detail(runs, RUN)
    assert sum(detail["histogram"]["counts"]) == 8


def test_a_strategy_page_naming_a_lead_run_shows_its_returns(world):
    runs, strategies = world
    page = record.strategy_page(runs, strategies, "ahead")
    [period] = page["periods"]
    stats = period["stats"]
    assert period["run_id"] == RUN and period["targets"] is None
    assert stats["net"] == 0.02 and stats["weekly_t"] == 3.5
    assert stats["win_rate"] == 0.75 and stats["median"] == 0.018  # a share, not a count
    assert stats["sharpe"] is None and stats["total"] is None


def test_lead_trades_are_returns_not_dollars(world):
    runs, _ = world
    found = record.trades(runs, RUN)
    assert found["dollars"] is False and found["count"] == 4
    first = found["rows"][0]  # newest first
    assert first["symbol"] == "DDD" and first["return"] == 0.02 and first["entry_price"] == 40.0
    assert first["exit_reason"] == "next_open" and "net" not in first


def test_the_targets_check_reads_a_run_with_no_account():
    from kinn.validation import targets

    items = targets.check({"slippage_2x": {"mean_return": 0.02}})
    assert [i["met"] for i in items] == [True, False, False]
    assert items[1]["value"] is None and items[2]["value"] is None
