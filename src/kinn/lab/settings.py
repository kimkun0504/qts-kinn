"""The settings of a Lab run: period, universe, entry, exit, book. One place, validated."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date

from kinn.data.seal import HOLDOUT_START

# The last day a position may be opened in each period. Exits may run on to the day before the
# seal (2023-11-08), so the last entries of 2023 have room for a 20-session hold.
LAST_ENTRY = date(2023, 10, 13)
PERIODS: dict[str, tuple[date, date, str]] = {
    "search": (date(2010, 1, 1), date(2017, 12, 31), "2010–2017 (search years)"),
    "early": (date(2005, 1, 1), date(2009, 12, 31), "2005–2009 (test years)"),
    "late": (date(2018, 1, 1), date(2022, 12, 31), "2018–2022 (test years)"),
    "check": (date(2023, 1, 1), LAST_ENTRY, "2023 to 13 October (check)"),
    "all": (date(2005, 1, 1), LAST_ENTRY, "2005 to 13 October 2023"),
}
FIRST_DAY = date(2004, 1, 2)
MAX_HOLD = 250
FIRST_MINUTE, OPEN_MINUTE, CLOSE_MINUTE = 240, 570, 960  # 04:00, 09:30, 16:00 New York time
MAX_PARAMS = 20


class SettingsError(ValueError):
    """A setting is missing, of the wrong kind or out of range. The message names it."""


@dataclass
class Universe:
    min_market_cap: float = 50e6
    max_market_cap: float | None = None
    min_price: float = 2.0
    min_dollar_volume: float = 250_000.0
    exclude_blank_checks: bool = False
    tickers: tuple[str, ...] = ()


@dataclass
class Entry:
    mode: str = "signal"  # "signal": every True; "rank": the top N scores each day
    top_n: int = 10
    rank_order: str = "highest"  # "highest" or "lowest" scores first
    side: str = "long"


@dataclass
class Exit:
    hold_days: int = 20
    stop_loss: float | None = None  # 0.10: get out 10% against the position (below a long's entry)
    take_profit: float | None = None  # 0.25: get out 25% in its favour


@dataclass
class Book:
    position_size: float = 2_000.0
    max_positions: int = 20  # 0: no limit; with both sides, on each side
    borrow_rate: float = 0.01


@dataclass
class Intraday:
    """A rule read and traded inside one day, from the minute bars (04:00 to 16:00)."""

    enabled: bool = False
    read_at: str = "09:35"  # the signal sees the trades before this minute
    enter_within: int = 2  # minutes from read_at in which the stock must trade to be entered
    exit_at: str = "close"  # "HH:MM", "close" (the closing auction) or "open" (the opening one)
    fill: str = "worst"  # the fill minute's "worst" price, its "last" trade or its "open"

    @property
    def read_minute(self) -> int:
        return minute_of(self.read_at)

    @property
    def exit_minute(self) -> int:
        """The minute the position is closed at: 570 for the open, 960 for the close."""
        if self.exit_at == "open":
            return OPEN_MINUTE
        return CLOSE_MINUTE if self.exit_at == "close" else minute_of(self.exit_at)


@dataclass
class Settings:
    period: str = "search"
    start: date | None = None  # only for period "custom"
    end: date | None = None
    universe: Universe = field(default_factory=Universe)
    entry: Entry = field(default_factory=Entry)
    exit: Exit = field(default_factory=Exit)
    book: Book = field(default_factory=Book)
    intraday: Intraday = field(default_factory=Intraday)
    params: dict[str, float] = field(default_factory=dict)  # the code reads data.params["name"]

    def window(self) -> tuple[date, date]:
        """(first day a signal may fire, last day a position may open)."""
        if self.period == "custom":
            assert self.start is not None and self.end is not None
            return self.start, self.end
        start, end, _ = PERIODS[self.period]
        return start, end

    def to_dict(self) -> dict:
        out = asdict(self)
        out["start"] = self.start.isoformat() if self.start else None
        out["end"] = self.end.isoformat() if self.end else None
        return out


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def _number(raw: dict, section: str, key: str, *, low: float, high: float | None = None,
            optional: bool = False, integer: bool = False) -> float | int | None:  # fmt: skip
    value = raw.get(key)
    name = f"{section}.{key}"
    if value is None or value == "":
        if optional:
            return None
        raise SettingsError(f"{name} is required")
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise SettingsError(f"{name} must be a number")
    try:
        number = float(value)
    except ValueError:
        raise SettingsError(f"{name} must be a number, not {value!r}") from None
    if number != number or number < low or (high is not None and number > high):
        span = f"between {low:g} and {high:g}" if high is not None else f"at least {low:g}"
        raise SettingsError(f"{name} must be {span} (got {number:g})")
    if integer:
        if number != int(number):
            raise SettingsError(f"{name} must be a whole number")
        return int(number)
    return number


def _day(value, name: str) -> date:
    try:
        return value if isinstance(value, date) else date.fromisoformat(str(value))
    except ValueError:
        raise SettingsError(f"{name} must be a date like 2015-06-30") from None


CLOCK = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
PARAM = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def minute_of(clock: str) -> int:
    """Minutes after midnight of a time written HH:MM."""
    found = CLOCK.match(clock)
    if not found:
        raise SettingsError(f"a time must be written HH:MM, like 09:28 (got {clock!r})")
    return int(found[1]) * 60 + int(found[2])


def clock_of(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _intraday(raw: dict, entry: dict) -> Intraday:
    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise SettingsError("intraday.enabled must be true or false")
    read_at, exit_at, fill = raw.get("read_at"), raw.get("exit_at"), raw.get("fill")
    if not isinstance(read_at, str) or not isinstance(exit_at, str):
        raise SettingsError("intraday.read_at and intraday.exit_at must be times like 09:28")
    try:
        read = minute_of(read_at)
    except SettingsError as error:
        raise SettingsError(f"intraday.read_at: {error}") from None
    if not FIRST_MINUTE <= read < CLOSE_MINUTE:
        raise SettingsError("intraday.read_at must be from 04:00 and before 16:00")
    if exit_at == "16:00":
        exit_at = "close"
    if exit_at == "open":
        if read >= OPEN_MINUTE:
            raise SettingsError("intraday.exit_at 'open' needs a read_at before 09:30")
    elif exit_at != "close":
        try:
            leave = minute_of(exit_at)
        except SettingsError as error:
            raise SettingsError(f"intraday.exit_at: {error} (or 'open' or 'close')") from None
        if not read < leave < CLOSE_MINUTE:
            raise SettingsError("intraday.exit_at must be after read_at and before 16:00, "
                                "or 'close'")  # fmt: skip
    if fill not in ("worst", "last", "open"):
        raise SettingsError("intraday.fill must be 'worst', 'last' or 'open'")
    within = _number(raw, "intraday", "enter_within", low=1, high=30, integer=True)
    if enabled and entry.get("mode") != "signal":
        raise SettingsError("an intraday rule needs entry.mode 'signal' (True where it trades)")
    if enabled and entry.get("side", "long") == "both":
        raise SettingsError("an intraday rule is 'long' or 'short', not both")
    return Intraday(enabled, clock_of(read), within, exit_at if exit_at in ("open", "close")
                    else clock_of(minute_of(exit_at)), fill)  # fmt: skip


def _params(raw: object) -> dict[str, float]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SettingsError("params must be an object of numbers, like {'min_move': 0.2}")
    if len(raw) > MAX_PARAMS:
        raise SettingsError(f"params: at most {MAX_PARAMS} numbers")
    out = {}
    for name in raw:
        if not isinstance(name, str) or not PARAM.match(name):
            raise SettingsError(f"params: {name!r} is not a name (lower-case letters, digits, _)")
        out[name] = float(_number(raw, "params", name, low=-1e15, high=1e15))
    return out


TICKER = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
MAX_TICKERS = 1_000


def _tickers(raw: object) -> tuple[str, ...]:
    if raw is None or raw == "":
        return ()
    if isinstance(raw, str):
        raw = re.split(r"[\s,;]+", raw)
    if not isinstance(raw, list | tuple) or not all(isinstance(t, str) for t in raw):
        raise SettingsError("universe.tickers must be a list of tickers")
    found = sorted({t.strip().upper() for t in raw if t.strip()})
    bad = [t for t in found if not TICKER.match(t)]
    if bad:
        raise SettingsError(f"universe.tickers: not a ticker: {', '.join(bad[:5])}")
    if len(found) > MAX_TICKERS:
        raise SettingsError(f"universe.tickers: at most {MAX_TICKERS:,} tickers")
    return tuple(found)


def parse(raw: dict | None, defaults: dict | None = None) -> Settings:
    """Settings from the page (``raw``) over the algorithm's ``SETTINGS`` (``defaults``) over
    the Lab's defaults. Raises :class:`SettingsError` with the field's name."""
    if raw is not None and not isinstance(raw, dict):
        raise SettingsError("settings must be an object")
    merged = _merge(_merge(asdict(Settings()), defaults or {}), raw or {})
    unknown = set(merged) - {"period", "start", "end", "universe", "entry", "exit", "book",
                             "intraday", "params"}  # fmt: skip
    if unknown:
        raise SettingsError(f"unknown settings: {', '.join(sorted(unknown))}")
    for section in ("universe", "entry", "exit", "book", "intraday"):
        if not isinstance(merged[section], dict):
            raise SettingsError(f"{section} must be an object")
        known = set(asdict(globals()[section.capitalize()]()))
        extra = set(merged[section]) - known
        if extra:
            raise SettingsError(f"unknown {section} settings: {', '.join(sorted(extra))}")

    period = merged["period"]
    start = end = None
    if period == "custom":
        start = _day(merged.get("start"), "start")
        end = min(_day(merged.get("end"), "end"), LAST_ENTRY)
        if start < date(2005, 1, 1):
            raise SettingsError("start must be on or after 2005-01-01")
        if start > end:
            raise SettingsError("start must come before end (the last entry is 2023-10-13)")
    elif period not in PERIODS:
        raise SettingsError(f"period must be one of {', '.join([*PERIODS, 'custom'])}")

    u, e, x, b = merged["universe"], merged["entry"], merged["exit"], merged["book"]
    universe = Universe(
        min_market_cap=_number(u, "universe", "min_market_cap", low=0),
        max_market_cap=_number(u, "universe", "max_market_cap", low=0, optional=True),
        min_price=_number(u, "universe", "min_price", low=0),
        min_dollar_volume=_number(u, "universe", "min_dollar_volume", low=0),
        exclude_blank_checks=u.get("exclude_blank_checks", False),
        tickers=_tickers(u.get("tickers")),
    )
    if not isinstance(universe.exclude_blank_checks, bool):
        raise SettingsError("universe.exclude_blank_checks must be true or false")
    if universe.max_market_cap is not None and universe.max_market_cap <= universe.min_market_cap:
        raise SettingsError("universe.max_market_cap must be above universe.min_market_cap")
    if e.get("mode") not in ("signal", "rank"):
        raise SettingsError("entry.mode must be 'signal' or 'rank'")
    if e.get("rank_order", "highest") not in ("highest", "lowest"):
        raise SettingsError("entry.rank_order must be 'highest' or 'lowest'")
    if e.get("side", "long") not in ("long", "short", "both"):
        raise SettingsError("entry.side must be 'long', 'short' or 'both'")
    if e.get("side") == "both" and e.get("mode") != "rank":
        raise SettingsError("entry.side 'both' needs entry.mode 'rank': it shorts the other end")
    entry = Entry(
        mode=e["mode"],
        top_n=_number(e, "entry", "top_n", low=1, high=500, integer=True),
        rank_order=e.get("rank_order", "highest"),
        side=e.get("side", "long"),
    )
    exit_ = Exit(
        hold_days=_number(x, "exit", "hold_days", low=1, high=MAX_HOLD, integer=True),
        stop_loss=_number(x, "exit", "stop_loss", low=0.001, high=0.99, optional=True),
        take_profit=_number(x, "exit", "take_profit", low=0.001, high=100, optional=True),
    )
    book = Book(
        position_size=_number(b, "book", "position_size", low=100, high=10_000_000),
        max_positions=_number(b, "book", "max_positions", low=0, high=10_000, integer=True),
        borrow_rate=_number(b, "book", "borrow_rate", low=0, high=1),
    )
    intraday = _intraday(merged["intraday"], e)
    settings = Settings(period, start, end, universe, entry, exit_, book, intraday,
                        _params(merged["params"]))  # fmt: skip
    if settings.window()[1] >= HOLDOUT_START:  # cannot happen; the seal is checked anyway
        raise SettingsError("The period reaches into the holdout.")
    return settings


SWEEPABLE = ("exit.hold_days", "exit.stop_loss", "exit.take_profit", "book.max_positions",
             "entry.top_n", "book.borrow_rate")  # fmt: skip
INTRADAY_SWEEPABLE = ("exit.stop_loss", "exit.take_profit", "book.max_positions")
MAX_SWEEP = 12


def sweep_settings(raw: dict | None, defaults: dict | None,
                   sweep: dict | None) -> list[tuple[float | None, Settings]]:  # fmt: skip
    """Each value of a sweep as the settings a run of it would use, checked the same way."""
    if not sweep:
        return []
    if not isinstance(sweep, dict) or sweep.get("field") not in SWEEPABLE:
        raise SettingsError(f"a sweep varies one of: {', '.join(SWEEPABLE)}")
    values = sweep.get("values")
    if not isinstance(values, list) or not 2 <= len(values) <= MAX_SWEEP:
        raise SettingsError(f"a sweep tries 2 to {MAX_SWEEP} values")
    if any(v is not None and not isinstance(v, int | float) for v in values) or any(
        isinstance(v, bool) for v in values
    ):
        raise SettingsError("a sweep's values must be numbers (or null for no stop or target)")
    if len({repr(v) for v in values}) != len(values):
        raise SettingsError("a sweep's values must all differ")
    section, key = sweep["field"].split(".")
    out = []
    for value in values:
        patch = {**(raw or {}), section: {**((raw or {}).get(section) or {}), key: value}}
        out.append((value, parse(patch, defaults)))
    if out[0][1].intraday.enabled and sweep["field"] not in INTRADAY_SWEEPABLE:
        raise SettingsError(f"an intraday rule can sweep: {', '.join(INTRADAY_SWEEPABLE)}")
    return out
