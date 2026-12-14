"""One run of an event lead (``kinn lead <strategy> --config <name>``): the three rules the
owner chose to read on the holdout (closing_bids, premarket_fade, after_hours long; each
strategy's HOLDOUT.md).

Each rule is the research's cell, read with the functions of its paper ledger, which tests
hold to the research's reading (``kinn.closing_bids_paper``, ``kinn.premarket_fade_paper``,
``kinn.after_hours_paper``). A run writes ``runs/<run_id>/`` with a manifest, every trade and
the verdict against the bar its config freezes, and counts as a trial of the strategy's family.
On the research build it reads only dates before the seal; ``unseal=True`` opens the owner's
unsealed build and needs the owner's token, like ``kinn swing``.
"""

from __future__ import annotations

import bisect
import csv
import gzip
import io
import json
import os
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from kinn import after_hours_paper as ahp
from kinn import closing_bids_paper as cbp
from kinn import premarket_fade_paper as pfp
from kinn.core.settings import HOLDOUT_START, Settings, load_settings
from kinn.data.store import DataStore
from kinn.registry import runs as registry
from kinn.validation.targets import MIN_NET_PER_TRADE_2X

REPO_ROOT = Path(__file__).resolve().parents[2]
NEW_YORK = ahp.NEW_YORK
WEEK_ZERO = date(2003, 12, 29)  # the research's week numbering
OPEN, NOON, CLOSE = 570, 720, 960
AFTER_FIRST, AFTER_LAST = 960, 1110  # results 8-Ks accepted 16:00 to 18:30
HOLDOUT_SEC = Path("holdout") / "sec" / "8k_results.jsonl.gz"
HOLDOUT_SEC_MANIFEST = HOLDOUT_SEC.with_name("8k_results.manifest.json")
# A lead run's metrics: returns a trade against a frozen bar (``summarize``), not an account's
# (``reporting.metrics``), so it has its own schema.
LEAD_METRICS_SCHEMA = "lead-metrics-1"


class RuleMismatch(Exception):
    """A config sets a value the shared screens (the paper modules' ``is_signal``) read from
    their own constants: the run would apply both, not the config's."""


# Values the paper modules' screens hold as constants; a config must agree with each, so the
# rule a run applies is the one its frozen config states.
SHARED_SCREENS = {
    "closing_bids": {"depth": cbp.DEPTH, "floor": cbp.FLOOR, "cap_min": cbp.CAP_MIN,
                     "min_auction": cbp.MIN_AUCTION},
    "premarket_fade": {"move": pfp.MOVE, "cap_min": pfp.CAP_MIN, "cap_max": pfp.CAP_MAX,
                       "min_dollars": pfp.MIN_DOLLARS, "min_price": pfp.MIN_PRICE},
}  # fmt: skip


def check_rule(rule: dict) -> None:
    """Refuse a config whose values the shared screens would override."""
    shared = SHARED_SCREENS.get(rule.get("type"), {})
    differ = [f"{k}: {rule[k]} (the screen uses {v})" for k, v in shared.items()
              if k in rule and float(rule[k]) != float(v)]  # fmt: skip
    if differ:
        raise RuleMismatch(
            "the config sets values the paper screens hold fixed, so they would not apply: "
            + "; ".join(differ)
        )


class NotReached(Exception):
    """The data does not reach far enough past the run's period to judge its last session."""


PANEL_COLUMNS = (
    "date, permaticker, symbol, category, open, high, low, close, prev_close, adv20_prev as adv, "
    "marketcap_prev as mcap"
)
RULES = ("closing_bids", "premarket_fade", "after_hours_long")


# -- costs, as the research -------------------------------------------------------------
def commission(price: float) -> float:
    return min(0.01, max(0.000175, 0.0035 / price))


def tier(adv: float | None) -> float:
    adv = adv or 0.0
    return 0.0025 if adv < 1e6 else 0.0010 if adv < 1e7 else 0.0005 if adv < 1e8 else 0.0002


# -- the SEC's results 8-Ks -------------------------------------------------------------
def sec_numbers(settings: Settings) -> dict[int, set[int]]:
    """{SEC number: the stocks (permatickers) of that company}, from the latest Sharadar
    ticker table on disk (read only), as the research's ``sec_times.numbers``."""
    snapshot = max((settings.raw_dir / "sharadar").iterdir())
    found: dict[int, set[int]] = defaultdict(set)
    archive = next(snapshot.glob("SHARADAR_TICKERS_*.zip"))
    with zipfile.ZipFile(archive) as z, z.open(z.namelist()[0]) as handle:
        for row in csv.DictReader(io.TextIOWrapper(handle, "utf-8")):
            match = re.search(r"CIK=0*(\d+)", row.get("secfilings") or "")
            if match and row["table"] == "SEP":
                found[int(match.group(1))].add(int(row["permaticker"]))
    return found


def accepted_at(text: str | None) -> tuple[date, int] | None:
    """The New York day and minute at which the SEC accepted a filing."""
    if not text:
        return None
    try:
        when = datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
    except ValueError:
        return None
    local = when.astimezone(NEW_YORK)
    return local.date(), local.hour * 60 + local.minute


def is_results(row: dict) -> bool:
    return row.get("form") == "8-K" and "2.02" in (row.get("items") or "").split(",")


def read_jsonl(path: Path) -> Iterable[dict]:
    with gzip.open(path, "rt") as handle:
        for line in handle:
            yield json.loads(line)


def results_filings(settings: Settings, unseal: bool) -> list[tuple[int, date, int]]:
    """(SEC number, day, minute) of every results 8-K on disk: the research's download
    (before the seal) and, on the unsealed build, the owner's holdout download."""
    paths = [settings.raw_dir / "sec" / "filing_times" / "8k.jsonl.gz"]
    if unseal:
        holdout_file = settings.data_dir / HOLDOUT_SEC
        if not holdout_file.exists():
            raise FileNotFoundError(
                f"{holdout_file} is missing: run tools/owner/download_edgar_times_holdout.py first"
            )
        paths.append(holdout_file)
    out = []
    for path in paths:
        for row in read_jsonl(path):
            when = accepted_at(row.get("accepted")) if is_results(row) else None
            if when:
                out.append((int(row["cik"]), *when))
    return out


def results_due(
    filings: list[tuple[int, date, int]], numbers: dict[int, set[int]], sessions: list[date]
) -> set[tuple[int, date]]:
    """(stock, session) whose results were due from noon on the session to the next open
    (the research's ``night_bids.filings``): a filing before the open, or on a day with no
    session, belongs to the night of the session before."""
    session_set, due = set(sessions), set()
    for cik, day, minute in filings:
        if cik not in numbers:
            continue
        if day in session_set and minute >= OPEN:
            session, at = day, minute
        else:
            i = bisect.bisect_left(sessions, day) - 1
            if i < 0:
                continue
            session, at = sessions[i], 1440 + minute
        if at >= NOON:
            for permaticker in numbers[cik]:
                due.add((permaticker, session))
    return due


def after_close(
    filings: list[tuple[int, date, int]], numbers: dict[int, set[int]], sessions: list[date]
) -> dict[tuple[int, date], int]:
    """{(stock, session): the first minute a results 8-K was accepted from 16:00 to 18:30 on
    that session} (the research's ``after_hours.events``, timing "after")."""
    session_set, found = set(sessions), {}
    for cik, day, minute in filings:
        if cik in numbers and day in session_set and AFTER_FIRST <= minute <= AFTER_LAST:
            for permaticker in numbers[cik]:
                key = (permaticker, day)
                found[key] = min(found.get(key, minute), minute)
    return found


# -- data ------------------------------------------------------------------------------
def panel_days(store: DataStore, first: date, last: date, where: str) -> dict[date, list[dict]]:
    """The panel's common stocks by session, each with the next session's open and previous
    close (split-safe: the next open against the close is ``open_next / prev_close_next``),
    one row per symbol and session (the highest dollar volume), as the research's tables."""
    table = store.panel(first, last + timedelta(days=14), columns=PANEL_COLUMNS)
    con = duckdb.connect()
    try:
        con.register("panel", table)
        rows = con.sql(
            f"""with p as (
                    select *, lead(open) over w as open_next,
                           lead(prev_close) over w as prev_close_next,
                           lead(date) over w as next_date
                    from panel
                    where prev_close > 0 and close > 0 and low > 0 and open > 0
                      and category like '%Common Stock%'
                    window w as (partition by permaticker order by date))
                select * from p where date between ? and ? and ({where})
                qualify row_number() over (partition by symbol, date order by adv desc) = 1
                order by date, symbol""",
            params=[first, last],
        ).to_arrow_table()
    finally:
        con.close()
    out: dict[date, list[dict]] = defaultdict(list)
    for row in rows.to_pylist():
        out[row["date"]].append(row)
    return out


def minute_path(store: DataStore, day: date) -> Path | None:
    found = store.minute_files(day, day)
    return found[0][1] if found else None


def minute_bars(
    path: Path, symbols: list[str], first: int = 0, last: int = 1439
) -> dict[str, list[ahp.MinuteBar]]:
    """One session's minute bars for ``symbols`` from ``first`` to ``last`` (minutes of the
    day, New York), by symbol, in time order."""
    if not symbols:
        return {}
    con = duckdb.connect()
    try:
        table = con.sql(
            f"""select symbol, minute_et, high, low, close, volume from '{path}'
                where symbol in (select unnest(?)) and minute_et between ? and ?
                order by symbol, minute_et""",
            params=[symbols, first, last],
        ).to_arrow_table()
    finally:
        con.close()
    cols = {n: table.column(n).to_pylist() for n in table.column_names}
    out: dict[str, list[ahp.MinuteBar]] = defaultdict(list)
    for i, symbol in enumerate(cols["symbol"]):
        out[symbol].append(
            ahp.MinuteBar(int(cols["minute_et"][i]), float(cols["high"][i]),
                          float(cols["low"][i]), float(cols["close"][i]),
                          float(cols["volume"][i]))
        )  # fmt: skip
    return out


def premarket(path: Path, min_dollars: float) -> dict[str, tuple[float, float]]:
    """{symbol: (last price before 09:28, dollars traded before 09:28)} for every stock that
    traded ``min_dollars`` or more before 09:28 (the research's ``month_job``)."""
    con = duckdb.connect()
    try:
        rows = con.execute(
            f"""select symbol, arg_max(close, minute_et), sum(close * volume) from '{path}'
                where minute_et < {pfp.READ} group by 1 having sum(close * volume) >= ?""",
            [min_dollars],
        ).fetchall()
    finally:
        con.close()
    return {s: (float(last), float(dollars)) for s, last, dollars in rows}


# -- the three rules --------------------------------------------------------------------
def trade_row(day: date, row: dict, gross: float, cost: float, cost_2x: float, **extra) -> dict:
    return {"day": day, "symbol": row["symbol"], "permaticker": int(row["permaticker"]),
            "mcap": float(row["mcap"]), "adv": float(row["adv"] or 0.0), "gross": gross,
            "cost": cost, "net": gross - cost, "net_2x": gross - cost_2x, **extra}  # fmt: skip


def closing_bids_day(
    day: date, rows: list[dict], bars: dict[str, list[ahp.MinuteBar]], due: set, rule: dict
) -> list[dict]:
    out = []
    for row in rows:
        if row["next_date"] is None:
            continue
        official = float(row["close"])
        read = cbp.reading(bars.get(row["symbol"], []), official)
        is_due = (int(row["permaticker"]), day) in due
        ok, _ = cbp.is_signal(read, official, "CS", row["mcap"], is_due)
        if not ok or read["late"] > -rule["depth"] or read["late"] < -rule["floor"]:
            continue
        gross = float(row["open_next"]) / float(row["prev_close_next"]) - 1
        allowance, fee = tier(row["adv"]), commission(official)
        out.append(trade_row(day, row, gross, 2 * allowance + 2 * fee, 4 * allowance + 2 * fee,
                             late=read["late"], before=read["before"],
                             at_1545=read["at_1545"]))  # fmt: skip
    return out


def premarket_fade_day(
    day: date, rows: list[dict], scan: dict, bars: dict[str, list[ahp.MinuteBar]], rule: dict
) -> list[dict]:
    out = []
    for row in rows:
        prev_close = float(row["prev_close"])
        read = pfp.reading(bars.get(row["symbol"], []), prev_close)
        ok, _ = pfp.is_signal(read, prev_close, "CS", row["mcap"])
        if not ok or row["symbol"] not in scan or read["move"] < rule["move"]:
            continue
        entry, official = read["entry"], float(row["close"])
        allowance, fee = tier(row["adv"]), commission(entry)
        out.append(trade_row(day, row, 1 - official / entry, 2 * fee + allowance,
                             2 * fee + 2 * allowance, move=read["move"], entry=entry,
                             entry_dollars=read["entry_dollars"]))  # fmt: skip
    return out


def after_hours_long_day(
    day: date, rows: list[dict], minutes: dict, bars: dict[str, list[ahp.MinuteBar]], rule: dict
) -> list[dict]:
    out = []
    for row in rows:
        minute = minutes.get((int(row["permaticker"]), day))
        if minute is None or row["next_date"] is None:
            continue
        read = ahp.reading(bars.get(row["symbol"], []), minute)
        if read is None or read["traded"] < rule["min_dollars"]:
            continue
        if read["entry_high"] < rule["min_price"]:
            continue
        if not rule["rise_min"] <= read["reaction"] < rule["rise_max"]:
            continue
        paid = read["entry_high"]
        to_open = float(row["open_next"]) / float(row["prev_close_next"])
        gross = to_open * read["base"] / paid - 1
        allowance, fee = tier(row["adv"]), commission(paid)
        out.append(trade_row(day, row, gross, allowance + 2 * fee, 2 * allowance + 2 * fee,
                             reaction=read["reaction"], paid=paid, accepted=minute,
                             reading_minute=read["reading_minute"],
                             entry_minute=read["entry_minute"], base=read["base"],
                             entry_dollars=read["entry_dollars"],
                             next_day=row["next_date"]))  # fmt: skip
    return out


# -- the verdict ------------------------------------------------------------------------
def weekly(values: np.ndarray, weeks: np.ndarray) -> tuple[float, float, int]:
    """Mean of the weekly means, its t-statistic, and the number of weeks (the research's)."""
    sums: dict[int, list[float]] = defaultdict(lambda: [0.0, 0])
    for v, w in zip(values, weeks, strict=True):
        sums[int(w)][0] += float(v)
        sums[int(w)][1] += 1
    means = np.array([s / n for s, n in sums.values()])
    if len(means) < 3:
        return 0.0, 0.0, len(means)
    mean = float(means.mean())
    return mean, mean / float(means.std(ddof=1) / len(means) ** 0.5), len(means)


def windows(start: date, end: date) -> list[tuple[date, date]]:
    """Twelve-month windows from ``start``; the last runs to ``end``."""
    out, first = [], start
    while first <= end:
        try:
            nxt = first.replace(year=first.year + 1)
        except ValueError:  # 29 February
            nxt = first.replace(year=first.year + 1, day=28)
        out.append((first, min(end, nxt - timedelta(days=1))))
        first = nxt
    return out


def measure(trades: list[dict], key: str, start: date, end: date) -> dict:
    if not trades:
        return {"trades": 0}
    net = np.array([t[key] for t in trades])
    weeks = np.array([(t["day"] - WEEK_ZERO).days // 7 for t in trades])
    _, t_stat, n_weeks = weekly(net, weeks)
    by_window = []
    for first, last in windows(start, end):
        mine = [t[key] for t in trades if first <= t["day"] <= last]
        by_window.append({"from": first.isoformat(), "to": last.isoformat(), "trades": len(mine),
                          "mean": float(np.mean(mine)) if mine else None})  # fmt: skip
    return {"trades": len(net), "mean_return": float(net.mean()), "median": float(np.median(net)),
            "weekly_t": t_stat, "weeks": n_weeks, "wins": float((net > 0).mean()),
            "worst": float(net.min()), "best": float(net.max()),
            "years_positive": sum(1 for w in by_window if w["mean"] is not None and w["mean"] > 0),
            "years": by_window}  # fmt: skip


def verdict(m: dict, bar: dict) -> str:
    if m["trades"] < bar["trades"]:
        return "too thin"
    passed = (
        m["mean_return"] >= bar["mean"]
        and m["weekly_t"] >= bar["weekly_t"]
        and m["years_positive"] >= bar["years_positive"]
    )
    return "pass" if passed else "fail"


def summarize(trades: list[dict], bar: dict, start: date, end: date) -> dict:
    one, two = measure(trades, "net", start, end), measure(trades, "net_2x", start, end)
    out = {"schema": LEAD_METRICS_SCHEMA, "trades": len(trades), "slippage_1x": one,
           "slippage_2x": two, "bar": bar, "verdict": verdict(one, bar)}  # fmt: skip
    if out["verdict"] == "pass" and two["mean_return"] <= 0:
        out["fragile"] = True
    out["target_2x"] = MIN_NET_PER_TRADE_2X  # decision 0017's net a trade at 2× slippage
    if two["trades"]:
        out["meets_0017_target"] = two["mean_return"] >= MIN_NET_PER_TRADE_2X
    return out


# -- the run ----------------------------------------------------------------------------
def load_config(name: str, config: str) -> tuple[dict, dict]:
    folder = REPO_ROOT / "strategies" / name
    meta = yaml.safe_load((folder / "strategy.yaml").read_text())
    cfg = yaml.safe_load((folder / "configs" / f"{config}.yaml").read_text()) or {}
    return meta, cfg


def check_reach(store: DataStore, settings: Settings, rule: dict, end: date) -> date:
    """The session after ``end``, which every rule needs (the next open) and which the SEC's
    results filings must reach (a filing up to that open makes a closing bid "due"; one on the
    evening of ``end`` is an after-hours signal). Raises NotReached rather than let the last
    days' signals be dropped, or treated as clean, without a word."""
    after = store.sessions(end + timedelta(days=1), end + timedelta(days=10))
    if not after:
        raise NotReached(f"the bars end by {end}; the session after it is needed for its next open")
    following = after[0]
    if rule["type"] in ("closing_bids", "after_hours_long") and end >= HOLDOUT_START:
        path = settings.data_dir / HOLDOUT_SEC_MANIFEST
        try:
            last = date.fromisoformat(str(json.loads(path.read_text())["last_filed"])[:10])
        except (OSError, ValueError, KeyError) as error:
            raise NotReached(
                f"{path} cannot be read ({error}); download the filings first"
            ) from None
        if last < following:
            raise NotReached(
                f"the SEC filings on disk end {last}; they must reach {following}, the session "
                f"after the period. Run tools/owner/download_edgar_times_holdout.py again"
            )
    return following


def find_trades(store: DataStore, settings: Settings, rule: dict, start: date, end: date,
                unseal: bool) -> list[dict]:  # fmt: skip
    kind = rule["type"]
    if kind not in RULES:
        raise ValueError(f"unknown rule type {kind!r}")
    sessions = store.sessions(start - timedelta(days=10), end + timedelta(days=10))
    filings = numbers = None
    if kind in ("closing_bids", "after_hours_long"):
        numbers = sec_numbers(settings)
        filings = [f for f in results_filings(settings, unseal)
                   if start - timedelta(days=10) <= f[1] <= end + timedelta(days=10)]  # fmt: skip
    due = results_due(filings, numbers, sessions) if kind == "closing_bids" else set()
    minutes = after_close(filings, numbers, sessions) if kind == "after_hours_long" else {}
    if kind == "closing_bids":
        where = (f"mcap >= {rule['cap_min']} and adv >= {rule['min_adv']} "
                 f"and close >= {rule['min_price']}")  # fmt: skip
    elif kind == "premarket_fade":
        where = (f"mcap >= {rule['cap_min']} and mcap < {rule['cap_max']} "
                 f"and prev_close >= {rule['min_price']}")  # fmt: skip
    else:
        where = (f"mcap >= {rule['cap_min']} and mcap < {rule['cap_max']} "
                 f"and adv >= {rule['min_adv']}")  # fmt: skip
    trades: list[dict] = []
    for year in range(start.year, end.year + 1):  # a year at a time, to bound memory
        first, last = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
        if first > last:
            continue
        days = panel_days(store, first, last, where)
        for day in sorted(days):
            path = minute_path(store, day)
            if path is None:
                continue
            rows = days[day]
            if kind == "closing_bids":
                bars = minute_bars(path, [r["symbol"] for r in rows], 900, cbp.AUCTION_LAST)
                trades += closing_bids_day(day, rows, bars, due, rule)
            elif kind == "premarket_fade":
                scan = premarket(path, rule["min_dollars"])
                floor = 1 + rule["move"]
                rows = [
                    r
                    for r in rows
                    if r["symbol"] in scan
                    and scan[r["symbol"]][0] >= floor * float(r["prev_close"])
                ]
                bars = minute_bars(path, [r["symbol"] for r in rows])
                trades += premarket_fade_day(day, rows, scan, bars, rule)
            else:
                rows = [r for r in rows if (int(r["permaticker"]), day) in minutes]
                bars = minute_bars(path, [r["symbol"] for r in rows])
                trades += after_hours_long_day(day, rows, minutes, bars, rule)
    return trades


def run(
    name: str,
    config: str,
    *,
    settings: Settings | None = None,
    scratch: bool = False,
    unseal: bool = False,
    agent: str | None = None,
    repo: Path = REPO_ROOT,
) -> Path:
    """One lead run, start to finish. Refuses uncommitted code unless ``scratch``.
    ``unseal=True`` runs on the owner's unsealed build: the one run on the holdout."""
    settings = settings or load_settings()
    meta, cfg = load_config(name, config)
    git = registry.git_state(repo)
    registry.check_clean(git, scratch=scratch)
    store = DataStore(settings, unseal=unseal)
    start = date.fromisoformat(str(cfg["period"]["start"]))
    end = date.fromisoformat(str(cfg["period"]["end"]))
    sessions = store.sessions(start, end)  # raises if the period reaches the holdout
    check_rule(cfg["rule"])
    check_reach(store, settings, cfg["rule"], end)
    agent = agent or os.environ.get("KINN_AGENT", "human")
    short = registry.config_hash(
        {"config": cfg, "commit": git["commit"], "build": store.build_id, "kind": "lead"}
    )
    run_id = registry.new_run_id(agent, name, short)
    run_dir = settings.runs_dir / run_id
    run_dir.mkdir(parents=True)
    manifest = {
        "schema": registry.MANIFEST_SCHEMA, "run_id": run_id, "kind": "lead", "strategy": name,
        "family": meta.get("family", name), "prior_trials": int(meta.get("prior_trials", 0)),
        "config": config, "config_hash": short, "resolved_config": cfg,
        "cost_calibration": meta.get("cost_calibration"), "git": git, "scratch": scratch,
        "agent": agent, "data_build_id": store.build_id, "bars_id": store.info["bars_id"],
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "sessions": len(sessions), "holdout": end >= HOLDOUT_START,
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"), "finished_at": None,
        "status": "running", "schemas": {"metrics": LEAD_METRICS_SCHEMA},
    }  # fmt: skip
    if unseal:
        manifest["unsealed"] = True
    registry.write_json(run_dir / "manifest.json", manifest)
    trades = find_trades(store, settings, cfg["rule"], start, end, unseal)
    trades.sort(key=lambda t: (t["day"], t["symbol"]))
    if trades:
        pq.write_table(pa.Table.from_pylist(trades), run_dir / "trades.parquet")
    registry.write_json(run_dir / "metrics.json", summarize(trades, cfg["bar"], start, end))
    manifest["status"] = "complete"
    manifest["finished_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    registry.write_json(run_dir / "manifest.json", manifest)
    return run_dir


def headline(run_dir: Path) -> str:
    m = json.loads((run_dir / "metrics.json").read_text())
    one, two = m["slippage_1x"], m["slippage_2x"]
    if not one["trades"]:
        return f"no trades; verdict: {m['verdict']}"
    years = ", ".join(
        f"{w['from'][:7]}: {w['trades']} at "
        + ("-" if w["mean"] is None else f"{100 * w['mean']:+.2f}%")
        for w in one["years"]
    )
    lines = [
        f"trades {one['trades']}; after costs {100 * one['mean_return']:+.2f}% a trade "
        f"(median {100 * one['median']:+.2f}%), weekly t {one['weekly_t']:.2f}, "
        f"{one['years_positive']} of {len(one['years'])} years positive; worst "
        f"{100 * one['worst']:+.1f}%",
        f"at 2x the allowance: {100 * two['mean_return']:+.2f}% a trade",
        f"by year: {years}",
        f"verdict against the frozen bar: {m['verdict']}"
        + (" (fragile: negative at 2x)" if m.get("fragile") else ""),
    ]
    return "\n".join(lines)
