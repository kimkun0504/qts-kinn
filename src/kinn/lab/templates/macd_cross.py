"""MACD on one-minute bars: buy just before it crosses up, sell just before it crosses down."""

SETTINGS = {
    "universe": {"min_market_cap": 10e9, "min_price": 5, "min_dollar_volume": 50e6},
    "intraday": {"enabled": True, "read_at": "04:00", "exit_at": "12:00", "fill": "open"},
    "book": {"max_positions": 0},
    "params": {"fast": 12, "slow": 26, "signal": 9, "lead": 2},
}


def minute_signal(day):
    """Two tables (minutes × stocks): where to buy and where to sell.

    The gap is MACD less its signal line. `lead` is how many minutes ahead of a
    cross to act: with the gap below zero and rising, it reaches zero in
    -gap / slope minutes at its present slope. Set lead to 0 to act on the minute
    the gap has changed sign instead. The numbers come from the settings panel
    (Parameters)."""
    p = day.params
    close = day.close
    macd = (
        close.ewm(span=p["fast"], adjust=False).mean()
        - close.ewm(span=p["slow"], adjust=False).mean()
    )
    gap = macd - macd.ewm(span=p["signal"], adjust=False).mean()
    if p["lead"] <= 0:
        before = gap.shift(1)
        return (gap > 0) & (before <= 0), (gap < 0) & (before >= 0)
    slope = gap.diff()
    minutes_to_cross = -gap / slope
    soon = minutes_to_cross <= p["lead"]
    buy = (gap < 0) & (slope > 0) & soon
    sell = (gap > 0) & (slope < 0) & soon
    return buy, sell
