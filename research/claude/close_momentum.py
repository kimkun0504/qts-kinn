"""strategies/close_momentum/HYPOTHESIS.md: SPY, QQQ and IWM from 15:30 to the close, in the
direction of the move from the prior close to 15:29.

    cd research/claude
    uv run python close_momentum.py collect
    uv run python close_momentum.py search
    uv run python close_momentum.py test       # reads 2013-2023 only if the search went forward
    uv run python close_momentum.py levered    # SSO and QLD, only after a pass

Reads nothing on or after the holdout start.
"""

from __future__ import annotations

import math
import sys
from datetime import date

import duckdb
import numpy as np

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.costs.model import load as load_costs
from kinn.data.store import DataStore

END = date(2023, 11, 8)
assert END < HOLDOUT_START
FUNDS = {"SPY": ("SPY",), "QQQ": ("QQQ", "QQQQ"), "IWM": ("IWM",)}
LEVERED = {"SSO": ("SSO",), "QLD": ("QLD",)}
ACCOUNT, CENT, CONDITION = 20_000.0, 0.01, 0.01
SEARCH = (date(2003, 9, 10), date(2012, 12, 31))
TEST = (date(2013, 1, 2), END)
RECENT = (date(2018, 1, 2), END)
DAY = r"(\d{4}-\d{2}-\d{2})\.parquet"  # the session, from the minute file's name
REGULAR = "minute_et between 570"


def folder():
    out = load_settings().data_dir / "research" / "close_momentum"
    out.mkdir(parents=True, exist_ok=True)
    return out


def collect() -> None:
    root = DataStore(load_settings()).bars_roots[0]
    names = [n for group in (*FUNDS.values(), *LEVERED.values()) for n in group]
    fund = "case " + " ".join(f"when m.symbol in {g + ('',)} then '{f}'"
                              for f, g in {**FUNDS, **LEVERED}.items()) + " end"  # fmt: skip
    con = duckdb.connect()
    con.execute("set threads=10")
    con.execute(
        f"""copy (
            with m as (
                select symbol,
                       cast(regexp_extract(filename, '{DAY}', 1) as date) as day,
                       arg_max(close, minute_et) filter (where {REGULAR} and 929) as c929,
                       max(open) filter (where minute_et = 930) as o930,
                       arg_max(close, minute_et) filter (where {REGULAR} and 959) as c959,
                       min(low) filter (where minute_et between 959 and 965) as lo_close,
                       max(high) filter (where minute_et between 959 and 965) as hi_close
                from read_parquet('{root}/minute/year=*/*.parquet', filename = true)
                where symbol in {tuple(names)} and minute_et between 570 and 965
                group by 1, 2),
            j as (
                select {fund} as fund, m.*, d.close as daily_close,
                       case when d.close between m.lo_close and m.hi_close then d.close
                            else m.c959 end as checked
                from m join read_parquet('{root}/daily/*.parquet') d
                  on d.symbol = m.symbol and d.date = m.day
                where m.day <= DATE '{END}')
            select *, lag(checked) over (partition by fund order by day) as prior_checked
            from j order by fund, day
        ) to '{folder()}/days.parquet' (format parquet)"""
    )
    print(con.sql(
        f"""select fund, count(*), min(day), max(day), sum((o930 is null)::int) as no_1530,
                   avg((checked = daily_close)::int) as daily_close_used
            from '{folder()}/days.parquet' group by 1 order by 1"""
    ).fetchall())  # fmt: skip


def trades(funds: dict, mult: float, exit_rule: str = "checked") -> dict[str, np.ndarray]:
    """Per fund-day: side, net dollars, net return. Zeros where nothing was traded."""
    costs = load_costs("ibkr_pro_tiered")
    t = duckdb.sql(
        f"""select fund, day, c929 / prior_checked - 1 as move, o930, {exit_rule} as out_price
            from '{folder()}/days.parquet'
            where fund in {tuple(funds) + ('',)} and o930 is not null and c929 is not null
              and prior_checked is not null and {exit_rule} is not null
            order by day, fund"""
    ).fetchnumpy()  # fmt: skip
    size = ACCOUNT / len(funds)
    net = np.zeros(len(t["day"]))
    ret = np.zeros(len(t["day"]))
    side = np.sign(t["move"]).astype(int)
    for i in np.flatnonzero(side != 0):
        s = int(side[i])
        entry = float(t["o930"][i]) + s * mult * CENT
        out = float(t["out_price"][i]) - s * mult * CENT
        n = math.floor(size / entry)
        auction = exit_rule == "checked"
        c1, f1 = costs.order_fees(side="buy" if s > 0 else "sell", value=n * entry, marketable=n,
                                  passive=0, auction=0)  # fmt: skip
        c2, f2 = costs.order_fees(side="sell" if s > 0 else "buy", value=n * out,
                                  marketable=0 if auction else n, passive=0,
                                  auction=n if auction else 0)  # fmt: skip
        net[i] = s * (out - entry) * n - c1 - f1 - c2 - f2
        ret[i] = net[i] / (n * entry)
    return {"fund": t["fund"].astype(str), "day": t["day"].astype("datetime64[D]"),
            "move": t["move"].astype(float), "side": side, "net": net, "ret": ret}  # fmt: skip


def read(t: dict, span: tuple[date, date], pick: np.ndarray) -> dict:
    sessions = np.array(DataStore(load_settings()).sessions(*span)).astype("datetime64[D]")
    inside = pick & (t["day"] >= sessions[0]) & (t["day"] <= sessions[-1])
    traded = inside & (t["side"] != 0)
    daily = np.bincount(np.searchsorted(sessions, t["day"][traded]), weights=t["net"][traded],
                        minlength=len(sessions))  # fmt: skip
    years = sessions.astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): float(daily[years == y].sum()) for y in np.unique(years)}
    equity = np.cumsum(daily)
    sd = daily.std(ddof=1)
    return {"trades": int(traded.sum()),
            "sharpe": daily.mean() / sd * math.sqrt(252) if sd > 0 else 0.0,
            "per_year": daily.sum() / (len(sessions) / 252), "total": float(daily.sum()),
            "bp": 1e4 * t["ret"][traded].mean() if traded.any() else float("nan"),
            "years_pos": sum(v > 0 for v in by_year.values()), "years": len(by_year),
            "drawdown": float((equity - np.maximum.accumulate(np.r_[0.0, equity])[:-1]).min()),
            "by_year": by_year}  # fmt: skip


def table(label: str, span: tuple[date, date], funds: dict = FUNDS) -> dict:
    print(f"\n{label}: {span[0]} to {span[1]}")
    print(f"{'cell':22}{'slip':>5}{'trades':>8}{'Sharpe':>8}{'$/year':>9}{'bp/trade':>10}"
          f"{'years+':>8}{'drawdown':>10}")  # fmt: skip
    out = {}
    for mult in (2, 1):
        t = trades(funds, mult)
        every = np.ones(len(t["day"]), dtype=bool)
        big = np.abs(t["move"]) >= CONDITION
        rows = [("POOLED every day", every), ("POOLED 1% cell", big)]
        rows += [(f"{f} every day", t["fund"] == f) for f in funds]
        rows += [(f"{f} 1%", (t["fund"] == f) & big) for f in funds]
        for name, pick in rows:
            r = read(t, span, pick)
            out[(name, mult)] = r
            print(
                f"{name:22}{mult:>4}x{r['trades']:>8}{r['sharpe']:>8.2f}{r['per_year']:>9,.0f}"
                f"{r['bp']:>10.2f}{r['years_pos']:>5}/{r['years']}{r['drawdown']:>10,.0f}"
            )
    t = trades(funds, 2, "c959")
    for name, pick in (("POOLED every day, 15:59", np.ones(len(t["day"]), dtype=bool)),
                       ("POOLED 1%, 15:59", np.abs(t["move"]) >= CONDITION)):  # fmt: skip
        r = read(t, span, pick)
        out[(name, 2)] = r
        print(
            f"{name:22}{2:>4}x{r['trades']:>8}{r['sharpe']:>8.2f}{r['per_year']:>9,.0f}"
            f"{r['bp']:>10.2f}{r['years_pos']:>5}/{r['years']}{r['drawdown']:>10,.0f}"
        )
    pooled = out[("POOLED every day", 2)]
    print(
        "pooled every day, 2x, by year: "
        + ", ".join(f"{y} {v:+,.0f}" for y, v in pooled["by_year"].items())
    )
    return out


def search() -> bool:
    out = table("SEARCH", SEARCH)
    go = out[("POOLED every day", 2)]["sharpe"] >= 0.8 and out[("POOLED 1% cell", 2)]["bp"] >= 8
    print(
        f"\nsearch bars (pooled Sharpe >= 0.8 and 1% cell >= 8 bp, at 2x): "
        f"{'FORWARD' if go else 'not met; the test years are not read'}"
    )
    return go


def test() -> bool:
    if not search():
        return False
    out = table("TEST", TEST)
    recent = table("TEST, 2018 on", RECENT)
    bars = (out[("POOLED every day", 2)]["sharpe"] >= 0.8, out[("POOLED 1% cell", 2)]["bp"] >= 8,
            recent[("POOLED every day", 2)]["total"] > 0)  # fmt: skip
    print(
        f"\ntest bars (Sharpe >= 0.8, 1% cell >= 8 bp, positive from 2018): {bars} -> "
        f"{'PASS' if all(bars) else 'FAIL'}"
    )
    return all(bars)


def levered() -> None:
    if not test():
        print("not run: the rule did not pass")
        return
    table("LEVERED (sizing only), from 2006-06-21", (date(2006, 6, 21), END), LEVERED)


if __name__ == "__main__" and sys.argv[1] != "followup":
    {"collect": collect, "search": search, "test": test, "levered": levered}[sys.argv[1]]()


def followup() -> None:
    """HYPOTHESIS.md, addendum of 2026-12-12: the pooled 1% cell, once, on 2013-2023."""
    out = table("TEST (addendum)", TEST)
    early = table("TEST 2013-2017", (date(2013, 1, 2), date(2017, 12, 29)))
    recent = table("TEST 2018 on", RECENT)
    cell = ("POOLED 1% cell", 2)
    bars = {"8 bp a trade": out[cell]["bp"] >= 8, "Sharpe 0.8": out[cell]["sharpe"] >= 0.8,
            "2013-2017 positive": early[cell]["total"] > 0,
            "2018 on positive": recent[cell]["total"] > 0}  # fmt: skip
    print(
        f"\naddendum bars, pooled 1% cell at 2x: {bars} -> "
        f"{'PASS' if all(bars.values()) else 'FAIL'}"
    )


if __name__ == "__main__" and sys.argv[1] == "followup":
    followup()
