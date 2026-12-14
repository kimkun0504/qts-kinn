"""The validation run of the gap-filtered opening range breakout, 2017-01-03 to 2023-11-08
(strategies/intraday_momentum/HYPOTHESIS.md, addendum of 2026-12-12). The rule is the
development code (momentum_data.py, momentum_study.py) with the four changes that addendum
names: Rule 201 on shorts, at most four positions, full IBKR fees, measured slippage.

    uv run python research/claude/orb_validation.py data --workers 8      # opening ranges
    uv run python research/claude/orb_validation.py candidates
    uv run python research/claude/orb_validation.py trades --workers 8
    uv run python research/claude/orb_validation.py report

Reads nothing on or after the holdout start, and refuses to.
"""

from __future__ import annotations

import argparse
import glob
import math
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.costs.model import load as load_costs
from kinn.data.store import DataStore
from kinn.validation.targets import VALIDATION_START

END = date(2023, 11, 8)
WARMUP = date(2016, 10, 3)  # the 14-session windows of early January need late 2016
assert END < HOLDOUT_START

POSITION, ACCOUNT, MAX_OPEN = 4_000.0, 20_000.0, 4
GAP = 0.03
SSR_DROP = 0.10
TICK = 0.01
BUCKETS = (20.0, 50.0, 100.0)  # $5-20 / $20-50 / $50-100 / over $100
# Measured on 605 development trades with ticks (momentum_fill_cost.py), basis points of price.
ENTRY_BP = {"one second": (13.74, 9.89, 7.79, 13.63), "at trigger": (7.12, 4.35, 4.42, 3.89)}
EXIT_BP = (8.47, 4.62, 4.02, 5.19)


def base_dir() -> Path:
    return load_settings().data_dir / "research" / "orb_validation"


def month_files(store: DataStore, start: date, end: date) -> dict[str, list[str]]:
    months: dict[str, list[str]] = {}
    for row in store.calendar(start, end).to_pylist():
        d = row["date"]
        assert d < HOLDOUT_START
        path = store.bars_root / "minute" / f"year={d.year}" / f"{d.isoformat()}.parquet"
        months.setdefault(d.isoformat()[:7], []).append(str(path))
    return months


# -- data: the opening range of every symbol, and its premarket low -------------------------


def data_month(job: dict) -> str:
    base = Path(job["out"])
    con = duckdb.connect()
    con.execute("set threads=1; set memory_limit='1500MB'")
    rows = []
    for f in job["files"]:
        day = Path(f).stem
        inside = "filter (minute_et between 570 and 574)"
        regular = "filter (minute_et between 570 and 584)"
        rows.append(
            con.execute(
                f"""select DATE '{day}' as day, symbol,
                           arg_min(open, minute_et) {regular} as or_open,
                           min(minute_et) {regular} as first_minute,
                           sum(volume) {inside} as or5_volume, max(high) {inside} as or5_high,
                           min(low) {inside} as or5_low,
                           arg_max(close, minute_et) {inside} as or5_close,
                           min(low) filter (minute_et between 240 and 569) as pre_low
                    from read_parquet('{f}') where minute_et between 240 and 584
                    group by symbol"""
            ).to_arrow_table()
        )  # fmt: skip
    tmp = base / f"{job['month']}.tmp"
    pq.write_table(pa.concat_tables(rows), tmp)
    tmp.replace(base / f"{job['month']}.or.parquet")
    return job["month"]


def data(workers: int) -> None:
    store = DataStore(load_settings())
    base = base_dir()
    base.mkdir(parents=True, exist_ok=True)
    months = month_files(store, WARMUP, END)
    jobs = [{"month": m, "files": f, "out": str(base)} for m, f in months.items()
            if not (base / f"{m}.or.parquet").exists()]  # fmt: skip
    with ProcessPoolExecutor(workers) as pool:
        for m in pool.map(data_month, jobs):
            print(m, flush=True)


# -- candidates: exactly the development selection, then the gap filter ---------------------


def candidates() -> None:
    store = DataStore(load_settings())
    base = base_dir()
    scratch = tempfile.mkdtemp()
    con = duckdb.connect(f"{scratch}/work.duckdb")
    con.execute(f"set memory_limit='6GB'; set threads=6; set temp_directory='{scratch}'")
    con.execute(
        f"""create table joined as
            select p.date as day, p.symbol, p.permaticker, p.high, p.low, p.close, p.volume,
                   p.prev_close, p.split_ratio, o.* exclude (day, symbol)
            from read_parquet('{store.root}/panel/*.parquet') p
            left join read_parquet('{base}/*.or.parquet') o
              on o.day = p.date and o.symbol = p.symbol
            where p.date between DATE '{WARMUP}' and DATE '{END}'"""
    )
    con.execute(
        """create table featured as
           select *, avg(greatest(high, prev_close) - least(low, prev_close)) over w as atr14,
                  avg(volume) over w as volume14, count(*) over w as sessions14,
                  max(abs(ln(split_ratio))) over w as split14,
                  avg(coalesce(or5_volume, 0)) over w as or5_usual,
                  lag(low) over p as prior_low, lag(prev_close) over p as prior_prev_close
           from joined
           window w as (partition by permaticker order by day
                        rows between 14 preceding and 1 preceding),
                  p as (partition by permaticker order by day)"""
    )
    con.execute(
        f"""copy (
              select * from (
                select day, symbol, atr14, close as official_close, or_open, prev_close,
                       or5_high as range_high, or5_low as range_low, pre_low,
                       or5_volume / or5_usual as relative_volume,
                       sign(or5_close - or_open)::int as direction,
                       coalesce(prior_low <= (1 - {SSR_DROP}) * prior_prev_close, false)
                           as ssr_prior,
                       row_number() over (partition by day
                                          order by or5_volume / or5_usual desc) as rank
                from featured
                where sessions14 = 14 and split14 < 1e-9 and abs(ln(split_ratio)) < 1e-9
                  and or_open > 5 and volume14 >= 1e6 and atr14 > 0.5 and or5_usual > 0
                  and or5_volume >= or5_usual)
              where rank <= 20 and direction <> 0
                and day between DATE '{VALIDATION_START}' and DATE '{END}'
              order by day, symbol) to '{base}/candidates.parquet' (format parquet)"""
    )
    print(con.execute(
        f"""select count(*), count(distinct day),
                   sum((direction * (or_open / prev_close - 1) >= {GAP})::int) as gapped,
                   sum((direction * (or_open / prev_close - 1) >= {GAP} and direction < 0)::int)
            from '{base}/candidates.parquet'"""
    ).fetchall())  # fmt: skip


# -- trades -------------------------------------------------------------------------------------


def simulate(c: dict, m, o, h, lo, cl, v, pre_low: float | None) -> dict:
    """One gap-filtered candidate. Bars are the regular session (09:30 to 15:59)."""
    d = int(c["direction"])
    level = c["range_high"] if d > 0 else c["range_low"]
    out = {"day": c["day"], "symbol": c["symbol"], "direction": d, "rank": int(c["rank"]),
           "relative_volume": float(c["relative_volume"]), "gap": float(c["gap"]),
           "level": float(level), "triggered": False, "ssr": False, "passive": False,
           "filled": False}  # fmt: skip
    for key in (
        "trigger_minute",
        "entry_minute",
        "entry",
        "exit_minute",
        "exit",
        "exit_kind",
        "worst",
    ):  # every row carries every field (pyarrow takes them from the first row)
        out[key] = None
    n = len(m)
    broke = (m >= 575) & ((h > level) if d > 0 else (lo < level))
    hit = np.flatnonzero(broke)
    if not len(hit):
        return out
    k = int(hit[0])
    out["triggered"] = True
    out["trigger_minute"] = int(m[k])
    i = k
    entry = max(level, o[k]) if d > 0 else min(level, o[k])
    if d < 0:
        floor = (1 - SSR_DROP) * c["prev_close"]
        lowest = float(lo[: k + 1].min())
        if pre_low is not None and pre_low == pre_low:
            lowest = min(lowest, float(pre_low))
        out["ssr"] = bool(c["ssr_prior"]) or lowest <= floor
        if out["ssr"]:  # a resting sell limit at the level; needs a later trade a cent above
            later = np.flatnonzero((np.arange(n) > k) & (h >= level + TICK - 1e-9))
            if not len(later):
                return out
            i, entry = int(later[0]), level
            out["passive"] = True
    out["filled"] = True
    out["entry_minute"], out["entry"] = int(m[i]), float(entry)
    typical = (h + lo + cl) / 3.0
    vwap = np.cumsum(typical * v) / np.maximum(np.cumsum(v), 1)
    crossed = np.flatnonzero((np.arange(n) >= i) & (d * (cl - vwap) < 0))
    if len(crossed) and int(crossed[0]) + 1 < n:
        j = int(crossed[0]) + 1
        out["exit_minute"], out["exit"], out["exit_kind"] = int(m[j]), float(o[j]), "vwap"
    else:
        out["exit_minute"], out["exit"], out["exit_kind"] = 960, float(cl[-1]), "close"
    worst = lo[i:] if d > 0 else h[i:]
    out["worst"] = float(d * (worst.min() if d > 0 else worst.max()) - d * entry) / entry
    return out


def trades_month(job: dict) -> str:
    base = Path(job["base"])
    con = duckdb.connect()
    con.execute("set threads=1; set memory_limit='1500MB'")
    wanted = con.execute(
        f"""select *, direction * (or_open / prev_close - 1) as gap
            from '{base}/candidates.parquet'
            where strftime(day, '%Y-%m') = '{job["month"]}'
              and direction * (or_open / prev_close - 1) >= {GAP}
            order by day, symbol"""
    ).to_arrow_table().to_pylist()  # fmt: skip
    rows = []
    by_day: dict[date, list[dict]] = {}
    for c in wanted:
        by_day.setdefault(c["day"], []).append(c)
    for f in job["files"]:
        day = date.fromisoformat(Path(f).stem)
        if day not in by_day:
            continue
        names = tuple(c["symbol"] for c in by_day[day]) + ("",)
        bars = con.execute(
            f"""select symbol, minute_et as minute, open, high, low, close, volume
                from read_parquet('{f}') where minute_et between 570 and 959
                  and symbol in {names} order by symbol, minute_et"""
        ).to_arrow_table()  # fmt: skip
        cols = {k: bars[k].to_numpy(zero_copy_only=False) for k in bars.column_names}
        sym = cols["symbol"].astype(str)
        starts = np.flatnonzero(np.r_[True, sym[1:] != sym[:-1]]) if len(sym) else []
        spans = dict(zip(sym[starts], zip(starts, np.r_[starts[1:], len(sym)], strict=True),
                         strict=True)) if len(sym) else {}  # fmt: skip
        for c in by_day[day]:
            if c["symbol"] not in spans:
                continue
            a, z = spans[c["symbol"]]
            fields = ("open", "high", "low", "close", "volume")
            series = [cols[k][a:z].astype(float) for k in fields]
            rows.append(simulate(c, cols["minute"][a:z].astype(int), *series, c["pre_low"]))
    out = base / "trades"
    out.mkdir(exist_ok=True)
    tmp = out / f"{job['month']}.tmp"
    pq.write_table(pa.Table.from_pylist(rows) if rows else pa.table({}), tmp)
    tmp.replace(out / f"{job['month']}.parquet")
    return job["month"]


def trades(workers: int) -> None:
    store = DataStore(load_settings())
    base = base_dir()
    months = month_files(store, VALIDATION_START, END)
    jobs = [{"month": m, "files": f, "base": str(base)} for m, f in months.items()
            if not (base / "trades" / f"{m}.parquet").exists()]  # fmt: skip
    with ProcessPoolExecutor(workers) as pool:
        for m in pool.map(trades_month, jobs):
            print(m, flush=True)


# -- report -------------------------------------------------------------------------------------


def load_trades() -> dict[str, np.ndarray]:
    files = [pq.read_table(f) for f in sorted(glob.glob(str(base_dir() / "trades" / "*.parquet")))]
    t = pa.concat_tables([f for f in files if f.num_columns], promote_options="default")
    return {k: t[k].to_numpy(zero_copy_only=False) for k in t.column_names}


def capped(t: dict, pick: np.ndarray, limit: int | None) -> np.ndarray:
    """Which of the picked trades the book takes with at most `limit` open at once."""
    take = np.zeros(len(pick), dtype=bool)
    idx = np.flatnonzero(pick)
    if limit is None:
        take[idx] = True
        return take
    day = t["day"].astype("datetime64[D]")
    order = idx[np.lexsort((-t["relative_volume"][idx], t["entry_minute"][idx], day[idx]))]
    open_exits: list[int] = []
    current = None
    for i in order:
        if day[i] != current:
            current, open_exits = day[i], []
        open_exits = [x for x in open_exits if x > t["entry_minute"][i]]
        if len(open_exits) < limit:
            take[i] = True
            open_exits.append(int(t["exit_minute"][i]))
    return take


def net_pnl(t: dict, fill: str, mult: float) -> np.ndarray:
    """Dollars per trade after fees and slippage (zeros where there was no fill)."""
    costs = load_costs("ibkr_pro_tiered")
    out = np.zeros(len(t["day"]))
    for i in np.flatnonzero(t["filled"].astype(bool)):
        e, x, s = float(t["entry"][i]), float(t["exit"][i]), int(t["direction"][i])
        n = math.floor(POSITION / e)
        if n <= 0:
            continue
        passive = bool(t["passive"][i])
        bucket = int(np.searchsorted(BUCKETS, e, side="right"))
        com_in, fee_in = costs.order_fees(side="buy" if s > 0 else "sell", value=n * e,
                                          marketable=0 if passive else n,
                                          passive=n if passive else 0, auction=0)  # fmt: skip
        com_out, fee_out = costs.order_fees(side="sell" if s > 0 else "buy", value=n * x,
                                            marketable=n, passive=0, auction=0)  # fmt: skip
        slip_in = 0.0 if passive else ENTRY_BP[fill][bucket] / 1e4 * e * n
        slip_out = EXIT_BP[bucket] / 1e4 * x * n
        out[i] = (s * (x - e) * n - com_in - fee_in - com_out - fee_out
                  - mult * (slip_in + slip_out))  # fmt: skip
    return out


def summary(sessions: np.ndarray, index: np.ndarray, pnl: np.ndarray, take: np.ndarray) -> dict:
    daily = np.bincount(index[take], weights=pnl[take], minlength=len(sessions))
    years = sessions.astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): float(daily[years == y].sum()) for y in np.unique(years)}
    equity = np.cumsum(daily)
    drawdown = float((equity - np.maximum.accumulate(np.r_[0.0, equity])[:-1]).min())
    sd = daily.std(ddof=1)
    return {"trades": int(take.sum()), "sharpe": daily.mean() / sd * math.sqrt(252) if sd else 0.0,
            "per_year": float(daily.sum() / (len(daily) / 252)),
            "years_positive": sum(v > 0 for v in by_year.values()), "years": len(by_year),
            "drawdown": drawdown, "by_year": by_year,
            "per_trade": float(pnl[take].mean()) if take.any() else 0.0,
            "win": float((pnl[take] > 0).mean()) if take.any() else 0.0}  # fmt: skip


def verdict(r: dict) -> str:
    bars = (r["sharpe"] >= 1.0, r["years_positive"] >= 5, r["drawdown"] > -10_000,
            r["per_year"] >= 2_000)  # fmt: skip
    return "PASS" if all(bars) else "fail " + "".join("y" if b else "n" for b in bars)


def report() -> None:
    store = DataStore(load_settings())
    t = load_trades()
    sessions = np.array([r["date"] for r in store.calendar(VALIDATION_START, END).to_pylist()])
    sessions = sessions.astype("datetime64[D]")
    assert sessions.max() < np.datetime64(HOLDOUT_START)
    index = np.searchsorted(sessions, t["day"].astype("datetime64[D]"))
    filled = t["filled"].astype(bool)
    s, ssr, passive = t["direction"], t["ssr"].astype(bool), t["passive"].astype(bool)
    print(
        f"gap-filtered candidates {len(filled)}; triggered {int(t['triggered'].sum())}; "
        f"filled {int(filled.sum())} ({len(sessions)} sessions)"
    )
    print(
        f"shorts triggered {int((t['triggered'] & (s < 0)).sum())}; under Rule 201 "
        f"{int((ssr & t['triggered']).sum())}, of which filled as resting limits "
        f"{int((ssr & filled).sum())}; longs triggered {int((t['triggered'] & (s > 0)).sum())}"
    )
    head = (f"{'line':44}{'trades':>7}{'Sharpe':>8}{'$/year':>9}{'years+':>8}{'drawdown':>10}"
            f"{'$/trade':>9}{'win':>6}  verdict")  # fmt: skip
    print(head)
    lines = [
        ("PRIMARY one second, 1x, both, cap 4", "one second", 1, filled, MAX_OPEN),
        ("one second, 2x, both, cap 4", "one second", 2, filled, MAX_OPEN),
        ("at trigger, 1x, both, cap 4", "at trigger", 1, filled, MAX_OPEN),
        ("at trigger, 2x, both, cap 4", "at trigger", 2, filled, MAX_OPEN),
        ("one second, 1x, long only, cap 4", "one second", 1, filled & (s > 0), MAX_OPEN),
        ("one second, 1x, short only, cap 4", "one second", 1, filled & (s < 0), MAX_OPEN),
        ("at trigger, 1x, short only, cap 4", "at trigger", 1, filled & (s < 0), MAX_OPEN),
        ("one second, 1x, both, no cap", "one second", 1, filled, None),
        ("gross (no fees, no slippage), both, cap 4", None, 0, filled, MAX_OPEN),
    ]
    results = {}
    for label, fill, mult, pick, limit in lines:
        if fill is None:
            e, x = t["entry"].astype(float), t["exit"].astype(float)
            n = np.floor(POSITION / np.where(filled, e, 1.0))
            pnl = np.where(filled, s * (x - e) * n, 0.0)
        else:
            pnl = net_pnl(t, fill, mult)
        take = capped(t, pick, limit)
        r = summary(sessions, index, pnl, take)
        results[label] = r
        print(f"{label:44}{r['trades']:>7}{r['sharpe']:>8.2f}{r['per_year']:>9,.0f}"
              f"{r['years_positive']:>5}/{r['years']}{r['drawdown']:>10,.0f}{r['per_trade']:>9.2f}"
              f"{100 * r['win']:>5.0f}%  {verdict(r)}")  # fmt: skip
    print("\nby year, $ (primary | one second 2x | at trigger 1x | short only, one second 1x)")
    keys = ["PRIMARY one second, 1x, both, cap 4", "one second, 2x, both, cap 4",
            "at trigger, 1x, both, cap 4", "one second, 1x, short only, cap 4"]  # fmt: skip
    for y in results[keys[0]]["by_year"]:
        print(f"  {y}  " + "  ".join(f"{results[k]['by_year'][y]:>9,.0f}" for k in keys))
    take = capped(t, filled, MAX_OPEN)
    e = t["entry"].astype(float)
    gross_pct = np.where(filled, s * (t["exit"].astype(float) - e) / np.where(filled, e, 1), 0)
    for name, pick in (("long", take & (s > 0)), ("short, marketable", take & (s < 0) & ~passive),
                       ("short, Rule 201 limit", take & passive)):  # fmt: skip
        if pick.any():
            print(
                f"gross per trade, {name:24} n={int(pick.sum()):5d} "
                f"{100 * gross_pct[pick].mean():+.3f}%  median price ${np.median(e[pick]):.1f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("data", "candidates", "trades", "report"))
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.stage == "data":
        data(args.workers)
    elif args.stage == "candidates":
        candidates()
    elif args.stage == "trades":
        trades(args.workers)
    else:
        report()


if __name__ == "__main__":
    main()
