"""What the three round 2 scripts share: spans, the checked close, fees, and the reading of a
daily profit series (weekly t, Sharpe, years). Definitions are in the plans' HYPOTHESIS.md."""

from __future__ import annotations

import math
from datetime import date

import numpy as np
from swing_earnings import weekly

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.costs.model import load as load_costs
from kinn.data.store import DataStore

END = date(2023, 11, 8)
assert END < HOLDOUT_START
COSTS = load_costs("ibkr_pro_tiered")
STORE = DataStore(load_settings())
ROOT = load_settings().data_dir / "research" / "intraday_round2"
SNAP = ROOT / "snap"
PANEL = f"{STORE.root}/panel/*.parquet"
COMMON = "category like '%Common Stock%'"
T_SEARCH = 3.0  # 9 cells: 9 x two-sided p(3.0) = 0.024 < 0.05, so t >= 3 also passes Holm


def sessions(start: date, end: date) -> list[date]:
    return STORE.sessions(start, min(end, END))


def full_sessions(start: date, end: date) -> set[date]:
    """Sessions with a 16:00 close (early closes left out)."""
    cal = STORE.calendar(start, min(end, END)).to_pydict()
    return {d for d, c in zip(cal["date"], cal["close_minute_et"], strict=True) if c == 960}


def checked_close(vclose, lo, hi, c1559) -> tuple[np.ndarray, np.ndarray]:
    """The vendor's daily close where it lies within the 15:59 to 16:05 range, else the last
    regular minute's close. Returns (price, whether the vendor close passed)."""
    vclose, lo, hi, c1559 = (np.asarray(a, dtype=float) for a in (vclose, lo, hi, c1559))
    ok = ~np.isnan(lo) & (vclose >= lo - 1e-9) & (vclose <= hi + 1e-9)
    return np.where(ok, vclose, c1559), ok


def fees(side: str, shares: int, price: float, *, marketable=0, auction=0) -> float:
    """Commission plus every other fee of one order, from ibkr_pro_tiered."""
    if shares <= 0:
        return 0.0
    c, f = COSTS.order_fees(
        side=side, value=shares * price, marketable=marketable, passive=0, auction=auction
    )
    return c + f


def half_spread(price: float, adv: float) -> float:
    """The platform's stated half-spread, as a fraction of price."""
    return COSTS.half_spread_bps(price, adv) / 1e4


def shares_for(money: float, price: float) -> int:
    return math.floor(money / price) if price > 0 else 0


def daily_series(days: list[date], pnl: dict[date, float]) -> np.ndarray:
    return np.array([pnl.get(d, 0.0) for d in days])


def reading(days: list[date], values: np.ndarray) -> dict:
    """Weekly t, Sharpe, total, per-year totals and dollars a year of a daily profit series."""
    d = np.array(days, dtype="datetime64[D]")
    weeks = d.astype("datetime64[W]").astype(int)
    years = d.astype("datetime64[Y]").astype(int) + 1970
    _, t, nweeks = weekly(values, weeks)
    sd = values.std(ddof=1)
    by_year = {int(y): float(values[years == y].sum()) for y in np.unique(years)}
    return {
        "days": len(values),
        "mean": float(values.mean()),
        "t": float(t),
        "weeks": nweeks,
        "sharpe": float(values.mean() / sd * 252**0.5) if sd > 0 else 0.0,
        "total": float(values.sum()),
        "per_year": float(values.sum() / (len(values) / 252)),
        "by_year": by_year,
        "years_pos": sum(v > 0 for v in by_year.values()),
    }
