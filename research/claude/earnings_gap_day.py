"""strategies/earnings_gap_day/HYPOTHESIS.md: the same-day leg of an earnings gap. Short on a
Rule 201 resting limit at the 5-minute low, long on a stop at the 5-minute high, out at 15:30.

    cd research/claude
    uv run python earnings_gap_day.py events
    uv run python earnings_gap_day.py trades
    uv run python earnings_gap_day.py search     # the four cells on 2010-2016
    uv run python earnings_gap_day.py test       # only cells that went forward, once each

Reads nothing on or after the holdout start.
"""

from __future__ import annotations

import math
import sys
import tempfile
from collections import defaultdict
from datetime import date

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import sec_times
from swing_earnings import weekly

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.costs.model import load as load_costs
from kinn.data.store import DataStore

FIRST, END = date(2005, 1, 3), date(2023, 11, 8)
assert END < HOLDOUT_START
OPEN_CUTOFF, CLOSE, EXIT_MINUTE = 565, 960, 930  # 09:25, 16:00, 15:30
POSITION, TICK, BORROW = 4_000.0, 0.01, 0.001
GAP, VOLUME = 0.10, 3.0
BUCKETS = (20.0, 50.0, 100.0)
ENTRY_BP = (13.74, 9.89, 7.79, 13.63)  # long entry, one second after the trigger (breakout ticks)
EXIT_BP = (8.47, 4.62, 4.02, 5.19)  # exit half-spread (breakout ticks)
CELLS = {"short 10-20%": (-1, 0.10, 0.20), "short 20%+": (-1, 0.20, 99.0),
         "long 10-20%": (1, 0.10, 0.20), "long 20%+": (1, 0.20, 99.0)}  # fmt: skip
PERIODS = {"search": (date(2010, 1, 4), date(2016, 12, 30)),
           "early": (date(2005, 1, 3), date(2009, 12, 31)),
           "late": (date(2017, 1, 3), END)}  # fmt: skip


def folder():
    out = load_settings().data_dir / "research" / "earnings_gap_day"
    out.mkdir(parents=True, exist_ok=True)
    return out


def session_of(days: list[date], when: tuple[date, int]) -> date | None:
    """D for a filing accepted from 16:00 on the session before D to 09:24 on D."""
    import bisect

    day, minute = when
    at = bisect.bisect_left(days, day)
    if at < len(days) and days[at] == day:
        if minute < OPEN_CUTOFF:
            return day
        if minute < CLOSE:
            return None  # during the session
        at += 1
    return days[at] if at < len(days) and (days[at] - day).days <= 5 else None


def events() -> None:
    store = DataStore(load_settings())
    stocks, days = sec_times.numbers(), sec_times.sessions()
    found: set[tuple[int, date]] = set()
    for row in sec_times.filings("8k.jsonl.gz"):
        if row["form"] != "8-K" or row["cik"] not in stocks:
            continue
        if "2.02" not in (row.get("items") or "").split(","):
            continue
        when = sec_times.accepted(row)
        d = session_of(days, when) if when else None
        if d is None or not FIRST <= d <= END:
            continue
        for permaticker in stocks[row["cik"]]:
            found.add((permaticker, d))
    table = pa.table({"permaticker": [k[0] for k in found], "day": [k[1] for k in found]})
    root = load_settings().data_dir / "research"
    con = duckdb.connect()
    con.execute(f"set threads=6; set memory_limit='8GB'; set temp_directory='{tempfile.mkdtemp()}'")
    con.register("ev", table)
    cols = "day, symbol, or_open, or5_volume, or5_high, or5_low"
    con.execute(
        f"""create table ranges as
            select {cols} from read_parquet('{root}/momentum/*.or.parquet')
            where day < DATE '2016-10-03'
            union all
            select {cols} from read_parquet('{root}/orb_validation/*.or.parquet')"""
    )
    con.execute(
        f"""copy (
            with pan as (
                select p.date as day, p.symbol, p.permaticker, p.category, p.prev_close,
                       p.split_ratio, p.adv20_prev, p.marketcap_prev
                from read_parquet('{store.root}/panel/*.parquet') p
                where p.date between DATE '2004-09-01' and DATE '{END}'
                  and p.permaticker in (select permaticker from ev)),
            j as (select pan.*, r.or_open, r.or5_volume, r.or5_high, r.or5_low
                  from pan left join ranges r on r.day = pan.day and r.symbol = pan.symbol),
            f as (select *, count(*) over w as sessions14,
                         max(abs(ln(split_ratio))) over w as split14,
                         avg(coalesce(or5_volume, 0)) over w as or5_usual
                  from j window w as (partition by permaticker order by day
                                      rows between 14 preceding and 1 preceding))
            select f.day, f.symbol, f.permaticker, f.prev_close, f.marketcap_prev, f.adv20_prev,
                   f.or_open, f.or5_high, f.or5_low, f.or5_volume, f.or5_usual,
                   f.or_open / f.prev_close - 1 as gap,
                   f.or5_volume / f.or5_usual as relative_volume
            from f join ev using (permaticker, day)
            where f.category like '%Common Stock%' and f.marketcap_prev >= 3e8
              and f.marketcap_prev < 2e9 and f.prev_close >= 5 and f.adv20_prev >= 1e6
              and f.sessions14 = 14 and f.split14 < 1e-9 and abs(ln(f.split_ratio)) < 1e-9
              and f.or_open is not null and f.or5_usual > 0
              and f.day between DATE '{FIRST}' and DATE '{END}'
            qualify row_number() over (partition by f.symbol, f.day order by f.permaticker) = 1
            order by day, symbol) to '{folder()}/events.parquet' (format parquet)"""
    )
    print(con.sql(
        f"""select count(*) as events,
                   sum((abs(gap) >= {GAP} and relative_volume >= {VOLUME})::int) as signals
            from '{folder()}/events.parquet'"""
    ).fetchall())  # fmt: skip


def simulate(e: dict, m, o, h, lo, cl, v) -> dict:
    d = 1 if e["gap"] > 0 else -1
    level = e["or5_high"] if d > 0 else e["or5_low"]
    out = {
        "day": e["day"],
        "symbol": e["symbol"],
        "direction": d,
        "gap": float(e["gap"]),
        "relative_volume": float(e["relative_volume"]),
        "triggered": False,
        "filled": False,
    }
    for key in ("entry_minute", "entry", "exit_1530", "exit_close", "exit_vwap", "worst"):
        out[key] = None
    n = len(m)
    hit = np.flatnonzero((m >= 575) & (m < EXIT_MINUTE) & ((h > level) if d > 0 else (lo < level)))
    if not len(hit):
        return out
    k = int(hit[0])
    out["triggered"] = True
    if d > 0:
        i, entry = k, max(level, o[k])
    else:  # Rule 201: a resting sell limit at the level, filled when a later minute trades above
        later = np.flatnonzero((np.arange(n) > k) & (m < EXIT_MINUTE) & (h >= level + TICK - 1e-9))
        if not len(later):
            return out
        i, entry = int(later[0]), level
    out["filled"], out["entry_minute"], out["entry"] = True, int(m[i]), float(entry)
    after = np.flatnonzero(m >= EXIT_MINUTE)
    x = int(after[0]) if len(after) else None
    out["exit_1530"] = float(o[x]) if x is not None else float(cl[-1])
    out["exit_close"] = float(cl[-1])
    typical = (h + lo + cl) / 3.0
    vwap = np.cumsum(typical * v) / np.maximum(np.cumsum(v), 1)
    crossed = np.flatnonzero((np.arange(n) >= i) & (d * (cl - vwap) < 0))
    j = int(crossed[0]) + 1 if len(crossed) else n
    out["exit_vwap"] = float(o[j]) if j < n else float(cl[-1])
    stop = x if x is not None else n
    path = np.r_[lo[i:stop], [out["exit_1530"]]] if d > 0 else np.r_[h[i:stop], [out["exit_1530"]]]
    out["worst"] = float(d * ((path.min() if d > 0 else path.max()) - entry) / entry)
    return out


def trades() -> None:
    store = DataStore(load_settings())
    wanted = duckdb.sql(
        f"""select * from '{folder()}/events.parquet'
            where abs(gap) >= {GAP} and relative_volume >= {VOLUME} order by day, symbol"""
    ).to_arrow_table().to_pylist()  # fmt: skip
    by_day = defaultdict(list)
    for e in wanted:
        by_day[e["day"]].append(e)
    rows = []
    for day, events_ in sorted(by_day.items()):
        assert day < HOLDOUT_START
        f = store.bars_root / "minute" / f"year={day.year}" / f"{day.isoformat()}.parquet"
        names = tuple(e["symbol"] for e in events_) + ("",)
        b = duckdb.sql(
            f"""select symbol, minute_et, open, high, low, close, volume from read_parquet('{f}')
                where minute_et between 570 and 959 and symbol in {names} order by 1, 2"""
        ).fetchnumpy()  # fmt: skip
        for e in events_:
            k = b["symbol"] == e["symbol"]
            if not k.any():
                continue
            fields = ("open", "high", "low", "close", "volume")
            rows.append(
                simulate(e, b["minute_et"][k].astype(int), *[b[c][k].astype(float) for c in fields])
            )
    pq.write_table(pa.Table.from_pylist(rows), folder() / "trades.parquet")
    t = pa.Table.from_pylist(rows)
    print(f"signals {len(wanted)}, with bars {t.num_rows}, triggered "
          f"{sum(t['triggered'].to_pylist())}, filled {sum(t['filled'].to_pylist())}")  # fmt: skip


def returns(t: dict, exit_key: str, mult: float) -> np.ndarray:
    """Net return per filled trade (dollars over the position), NaN where not filled."""
    costs = load_costs("ibkr_pro_tiered")
    out = np.full(len(t["day"]), np.nan)
    for i in np.flatnonzero(t["filled"].astype(bool)):
        e, x, s = float(t["entry"][i]), float(t[exit_key][i]), int(t["direction"][i])
        n = math.floor(POSITION / e)
        if n <= 0:
            continue
        b = int(np.searchsorted(BUCKETS, e, side="right"))
        if s > 0:
            c1, f1 = costs.order_fees(side="buy", value=n * e, marketable=n, passive=0, auction=0)
            c2, f2 = costs.order_fees(side="sell", value=n * x, marketable=n, passive=0, auction=0)
            slip, borrow = ENTRY_BP[b] / 1e4 * e * n + EXIT_BP[b] / 1e4 * x * n, 0.0
        else:
            c1, f1 = costs.order_fees(side="sell", value=n * e, marketable=0, passive=n, auction=0)
            c2, f2 = costs.order_fees(side="buy", value=n * x, marketable=n, passive=0, auction=0)
            slip, borrow = EXIT_BP[b] / 1e4 * x * n, BORROW * n * e
        net = s * (x - e) * n - c1 - f1 - c2 - f2 - mult * slip - borrow
        out[i] = net / (n * e)
    return out


def load() -> dict[str, np.ndarray]:
    t = pq.read_table(folder() / "trades.parquet")
    d = {k: t[k].to_numpy(zero_copy_only=False) for k in t.column_names}
    d["day"] = d["day"].astype("datetime64[D]")
    return d


def cell_mask(t: dict, cell: str, period: str) -> np.ndarray:
    side, low, high = CELLS[cell]
    a, z = PERIODS[period]
    gap = np.abs(t["gap"].astype(float))
    return ((t["direction"] == side) & (gap >= low) & (gap < high)
            & (t["day"] >= np.datetime64(a)) & (t["day"] <= np.datetime64(z)))  # fmt: skip


def read(t: dict, mask: np.ndarray, net: np.ndarray) -> dict:
    keep = mask & ~np.isnan(net)
    r = net[keep]
    weeks = t["day"][keep].astype("datetime64[W]").astype(int)
    years = t["day"][keep].astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): float(r[years == y].sum()) for y in np.unique(years)}
    _, tstat, nweeks = weekly(r, weeks) if len(r) else (0.0, 0.0, 0)
    return {"n": int(keep.sum()), "mean": float(r.mean()) if len(r) else float("nan"),
            "t": float(tstat), "weeks": nweeks, "by_year": by_year,
            "years_pos": sum(v > 0 for v in by_year.values())}  # fmt: skip


def forward(r2: dict) -> bool:
    return (r2["n"] >= 150 and r2["mean"] >= 0.01 and r2["t"] >= 2.5
            and r2["years_pos"] >= 6)  # fmt: skip


def search() -> list[str]:
    t = load()
    net2, net1 = returns(t, "exit_1530", 2), returns(t, "exit_1530", 1)
    gross = np.where(
        t["filled"].astype(bool),
        t["direction"]
        * (
            t["exit_1530"].astype(float)
            / np.where(t["filled"].astype(bool), t["entry"].astype(float), 1)
            - 1
        ),
        np.nan,
    )
    diag = {"close": returns(t, "exit_close", 2), "vwap": returns(t, "exit_vwap", 2)}
    print("search 2010-01-04 to 2016-12-30, exit at 15:30; net at 2x unless marked\n")
    print(
        f"{'cell':14}{'signals':>8}{'trig':>6}{'fill':>6}{'trades':>7}{'gross':>8}{'net1x':>8}"
        f"{'net2x':>8}{'wk t':>7}{'yrs+':>6}  {'close 2x':>9}{'vwap 2x':>9}{'worst med':>10}"
        "  verdict"
    )
    went = []
    for cell in CELLS:
        mask = cell_mask(t, cell, "search")
        r2, r1, g = read(t, mask, net2), read(t, mask, net1), read(t, mask, gross)
        dc, dv = read(t, mask, diag["close"]), read(t, mask, diag["vwap"])
        worst = t["worst"].astype(float)[mask & t["filled"].astype(bool)]
        ok = forward(r2)
        if ok:
            went.append(cell)
        print(f"{cell:14}{int(mask.sum()):>8}{int((mask & t['triggered']).sum()):>6}"
              f"{int((mask & t['filled']).sum()):>6}{r2['n']:>7}{100 * g['mean']:>7.2f}%"
              f"{100 * r1['mean']:>7.2f}%{100 * r2['mean']:>7.2f}%{r2['t']:>7.2f}"
              f"{r2['years_pos']:>4}/7  {100 * dc['mean']:>8.2f}%{100 * dv['mean']:>8.2f}%"
              f"{100 * np.median(worst) if len(worst) else float('nan'):>9.2f}%  "
              f"{'FORWARD' if ok else 'no'}")  # fmt: skip
        print(
            "   by year, net 2x, sum of returns: "
            + ", ".join(f"{y} {100 * v:+.1f}" for y, v in r2["by_year"].items())
        )
    print(f"\ncells going forward: {went or 'none'}")
    return went


def test() -> None:
    went = search()
    if not went:
        print("no cell went forward: the test years are not read")
        return
    t = load()
    net2, net1 = returns(t, "exit_1530", 2), returns(t, "exit_1530", 1)
    for cell in went:
        for period in ("early", "late"):
            mask = cell_mask(t, cell, period)
            r2, r1 = read(t, mask, net2), read(t, mask, net1)
            print(
                f"{cell:14} {period:6} trades {r2['n']:4d}  net 1x {100 * r1['mean']:+.2f}%  "
                f"net 2x {100 * r2['mean']:+.2f}%  weekly t {r2['t']:.2f}  years+ "
                f"{r2['years_pos']}/{len(r2['by_year'])}  {'pass' if r2['mean'] > 0 else 'FAIL'}"
            )


if __name__ == "__main__":
    {"events": events, "trades": trades, "search": search, "test": test}[sys.argv[1]]()
