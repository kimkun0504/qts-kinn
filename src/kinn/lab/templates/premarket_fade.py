"""Premarket fade: short a stock that is up 20% before the open, out by 09:38."""

SETTINGS = {
    "universe": {"min_market_cap": 0, "min_price": 1, "min_dollar_volume": 0},
    "intraday": {"enabled": True, "read_at": "09:28", "exit_at": "09:38", "fill": "worst"},
    "entry": {"side": "short"},
    "exit": {"take_profit": 0.03},
    "book": {"max_positions": 0},
    "params": {"min_move": 0.20, "max_move": 10.0, "min_dollars": 50_000},
}


def signal(data):
    """True where the stock is sold short at the read time.

    data.move is the last trade before the read time against yesterday's close, and
    data.dollars_so_far is what has traded since 04:00. The numbers come from the settings
    panel (Parameters), so you can change them there without touching this code."""
    p = data.params
    risen = (data.move >= p["min_move"]) & (data.move < p["max_move"])
    return risen & (data.dollars_so_far >= p["min_dollars"])
