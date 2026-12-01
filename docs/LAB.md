# The Lab: run your own algorithm on every stock

Open the Workbench (`uv run python -m apps.workbench`, then http://127.0.0.1:8321) and choose
**Lab** in the side rail. Write an algorithm, set the period and the rules, press **Run**
(⌘↵; ⌘S saves; **Format** lays the code out with ruff's formatter, which reads the code and
never runs it). The run goes through every stock in the universe you chose and shows what the
algorithm made, year by year and stock by stock. Why it is built this way: [decision 0023](decisions/0023-research-lab.md).

## An algorithm

An algorithm is a Python file with one required function, `signal(data)`:

```python
"""Volume breakout: a new 50-day high on three times the usual dollar volume."""


def signal(data):
    close = data.close
    high_50 = close.rolling(50).max().shift(1)  # the high of the 50 sessions before today
    usual = data.dollar_volume.rolling(20).mean().shift(1)
    return (close > high_50) & (data.dollar_volume > 3 * usual)
```

- `data.close`, `data.dollar_volume` and every other field are **pandas DataFrames**: one row
  per session, one column per stock (labelled by ticker). Use any pandas or numpy you like.
- `signal` returns a DataFrame of the same shape. **`True` on a day means "buy at the next
  open".** Missing values and `False` mean nothing.
- The value on a row may use only that row and earlier rows (that day's close is known; the
  next day's is not). The Lab checks this on every run: it runs your code again on the data cut
  off at two dates, and if the signals up to a cut-off change, the run is marked **The code
  looks ahead**, with the first stock and day that changed. The usual causes are a
  `shift(-1)`, a centered rolling window, or a statistic over the whole column
  (`close.mean()`, `rank(pct=True)` down the dates).
- Each `data.<field>` gives you your own table: change it as you like (pandas copies it on the
  first change, so the data underneath and your other tables stay as they were).
  `.to_numpy()` on one is read-only; use `.to_numpy(copy=True)` to write into the array.

Optional parts:

```python
def exit_signal(data):
    """True where an open position should be sold at the next open."""
    return data.close < data.close.rolling(10).mean()


SETTINGS = {  # defaults for the settings panel; the panel can change them
    "universe": {"min_market_cap": 50e6, "max_market_cap": 300e6},
    "exit": {"hold_days": 20, "stop_loss": 0.15},
}
```

**Ranking mode.** Set *Entry* to *Top scores* and return numbers instead of `True`/`False`: each
day the Lab buys the N best-scored stocks (or the N lowest) among those it does not already
hold. NaN means no score. To hold a portfolio refreshed once a month, return scores only on the
first session of each month (NaN on the other days) and hold about 21 sessions.

```python
def signal(data):
    """12-1 momentum: the return over the last year, skipping the latest month."""
    return data.adj_close.shift(21) / data.adj_close.shift(252) - 1
```

## Intraday rules: read at a minute, in and out the same day

A daily rule signals at the close and buys the next open. An **intraday rule** is read at a
minute you choose, from 04:01 to 15:59 New York time, and its position is closed the same
day. Turn it on under **Timing** in the settings panel, or in the code:

```python
"""Premarket fade: short a stock that is up 20% before the open, out by 09:38."""

SETTINGS = {
    "intraday": {"enabled": True, "read_at": "09:28", "exit_at": "09:38", "fill": "worst"},
    "entry": {"side": "short"},
    "exit": {"take_profit": 0.03},
    "params": {"min_move": 0.20, "min_dollars": 50_000},
}


def signal(data):
    p = data.params
    return (data.move >= p["min_move"]) & (data.dollars_so_far >= p["min_dollars"])
```

`signal` works as before (a table of True/False by session and stock), but it sees the day
**as it stood at the read time**:

| Field | What it is |
|---|---|
| `price` | The last trade before the read time |
| `move` | `price` ÷ the previous close − 1 (0.2 = up 20% on yesterday's close) |
| `since_open` | `price` ÷ the day's first regular trade − 1 (empty before 09:30) |
| `high_so_far`, `low_so_far` | The highest and lowest trade from 04:00 to the read time |
| `volume_so_far`, `dollars_so_far`, `trades_so_far` | What has traded from 04:00 to the read time |
| `prev_close` | The previous session's close, in today's share units |

**Daily fields are the session before's.** At 09:28 today's close, volume and filings are not
known, so in an intraday rule `data.close`, `data.returns`, `data.volume`, `data.earnings` and
every other field marked *that day* give the previous session's value
(`data.close.rolling(20).mean()` is the 20-day average up to yesterday). `market_cap`, `adv20`
and the fundamentals are unchanged. The Data tab marks which is which.

**What happens on a True:**

- **In.** The first minute the stock trades at or after the read time, if that is within
  *Enter within* minutes (2 unless set); otherwise no trade. One position a stock a session.
- **Out**, first come: the **take profit** (a resting order: for a short, a buy order that far
  under the short price, filled at its own price only when a later minute trades through
  it); the **stop loss**; then the way out you chose: *At a time* (the first minute traded at
  or after it), *At the open* (the opening auction, for a read time before 09:30) or *At the
  close* (the closing auction). A minute that reaches the stop and the target counts as the
  stop. A stock with no trade after the exit time is closed at the day's close.
- **Fills.** *Worst* (the default): the order gets the worst price of its minute, the low for
  a sale and the high for a purchase, and so do the stop and the timed exit; no spread is
  added, so 1× and 2× costs are the same. *Last trade*: the minute's last trade, with the cost
  model's half-spread added (doubled at 2×). The truth is between the two; a result that
  needs *Last trade* to be positive depends on getting good fills.
- **Shorts** pay no borrow fee, because nothing is held overnight. Whether the shares could
  be borrowed at that minute is **not checked**, and in small stocks that are up sharply it
  often is not possible.
- A trade is not set against the universe's average, and the book is not set against SPY:
  both are daily measures.

**Parameters.** Numbers the code reads as `data.params["name"]` and declares in
`SETTINGS["params"]` get a box each under **Parameters** in the settings panel, so a
threshold can be changed and re-run without editing the code (daily rules can use them too).
Changing one makes new signals, so it is a new run and a new trial; a sweep cannot vary a
parameter.

**Speed.** The first run at a new read time reads the minute bars before that minute, about
half a second a month of history, and keeps the result (`lab/cache/intraday/`, the six most
recent read times). Later runs at the same read time start at once. Intraday fields begin
45 calendar days before the period, enough for a 20-session average of them.

**Limits.** Signals only (no ranking mode); long or short, not both; sweeps of the stop, the
target and the position cap; `exit_signal` is ignored. A rule that signals more than a few
hundred thousand times is refused: tighten it or shorten the period. Template:
`premarket_fade`.

## Minute rules: trade on every minute

An intraday rule is read once a day. A **minute rule** follows each stock minute by minute
and can trade it many times a day. Write `minute_signal(day)` instead of `signal(data)`:

```python
"""MACD on one-minute bars: buy just before it crosses up, sell just before it crosses down."""

SETTINGS = {
    "intraday": {"enabled": True, "read_at": "04:00", "exit_at": "12:00", "fill": "open"},
    "params": {"fast": 12, "slow": 26, "signal": 9, "lead": 2},
}


def minute_signal(day):
    p = day.params
    close = day.close
    macd = (
        close.ewm(span=p["fast"], adjust=False).mean()
        - close.ewm(span=p["slow"], adjust=False).mean()
    )
    gap = macd - macd.ewm(span=p["signal"], adjust=False).mean()
    slope = gap.diff()
    soon = -gap / slope <= p["lead"]
    return (gap < 0) & (slope > 0) & soon, (gap > 0) & (slope < 0) & soon
```

The Lab calls it once a session with `day`, that session's one-minute bars from 04:00 to the
end of the window, for the stocks in the universe that morning. It returns **two tables** of
True/False shaped like `day.close` (a row a minute, a column a stock): where to get in and
where to get out.

| On `day` | What it is |
|---|---|
| `close` | The minute's last trade, carried forward through minutes without one |
| `open`, `high`, `low` | The minute's first, highest and lowest trade (empty when nothing traded) |
| `volume`, `traded` | Shares traded in the minute; whether anything traded |
| `prev_close` | The previous session's close, a value a stock |
| `minutes` | The row labels: minutes of the day, 240 for 04:00, 570 for 09:30 |
| `date`, `params` | The session's date; the numbers from the settings panel |

- **Orders.** A True on a minute's row is acted on in the next minute the stock trades: a way
  in only within *Enter within* minutes (otherwise dropped), a way out whenever it next
  trades. One position a stock at a time; after getting out it can get in again.
- **The window.** *Trade from* is the first minute a signal counts (indicators still see the
  bars from 04:00 before it). No position is opened when its fill could fall past *Flat by*,
  and at that time everything is closed at the next trade (at the day's close if the stock
  does not trade again).
- **Fills.** *First*: the first trade of the fill minute plus the half-spread (the usual
  choice for a rule that acts on a finished bar). *Last*: its last trade plus the half-spread.
  *Worst*: its worst price and no spread. Stop loss and take profit work as in an intraday
  rule.
- **Each session starts fresh.** Nothing is carried from the day before, so an indicator is
  still warming up in its first minutes.
- **Lookahead.** On six sessions the rule is run again on the bars cut off at mid-window, and
  its answers up to the cut must not change; the run is marked if they do (a `shift(-1)`, a
  centered window, or `.max()` over the whole day).
- **Size.** Every round trip is kept, so a rule that trades thousands of stocks many times a
  day is refused past six million trades: narrow the universe or shorten the period. About
  0.04 seconds a session for 500 stocks.

Not for minute rules yet: ranking, long and short together, sweeps, the universe's average.
Template: `macd_cross`.

## The data

Every field is a DataFrame (sessions × stocks) unless marked. Everything comes through the
platform's sealed data store: **nothing on or after 2023-11-09 can be read**.

| Field | What it is | Known |
|---|---|---|
| `open`, `high`, `low`, `close` | The day's prices, as traded that day | that day |
| `adj_close` | Close adjusted for splits; use it for returns across days | that day |
| `returns` | Close-to-close return, split-adjusted | that day |
| `volume` | Shares traded | that day |
| `dollar_volume` | Close × volume | that day |
| `transactions` | Number of trades (Massive day bars) | that day |
| `trade_size` | Shares per trade (volume ÷ transactions) | that day |
| `market_cap` | Market value at the previous close | before the open |
| `adv20` | Median dollar volume of the previous 20 sessions | before the open |
| `eligible` | In the universe you chose | before the open |
| `earnings` | A results 8-K (item 2.02) was filed that day | that day |
| `filing` | Any 8-K was filed that day | that day |
| `revenue`, `gross_profit`, `operating_income`, `net_income`, `operating_cash_flow`, `capex`, `free_cash_flow`, `eps`, `dividends_per_share` | As reported, trailing twelve months | the session after filing |
| `equity`, `assets`, `liabilities`, `debt`, `cash`, `shares`, `book_value_per_share` | As reported, latest quarter | the session after filing |
| `sector`, `industry`, `exchange`, `name` | One value per stock (pandas Series) | static |
| `spy` | SPY's close (Series by session) | that day |
| `universe_return` | Equal-weight average daily return of the eligible stocks (Series) | that day |

Fields load the first time your code uses them, so an algorithm that reads only `close` and
`volume` runs much faster than one that reads everything. `data.fields()` lists them, and the
**Data** tab beside the editor lists them with a search: click one for an example and a copy
button. Nothing in the Data tab writes into your code; typing `data.` in the editor offers every
field to pick from.

Columns are the stocks that were in the universe on at least one day of the period, in the
order of their company id. A stock is `eligible` on a morning when the universe's filters pass
on the previous close and it traded within the last 10 calendar days (one back from a longer
halt waits a session).

**Named stocks.** `"universe": {"tickers": ["AAPL", "MSFT"]}` (or *Only these stocks* in the
settings panel, which can fill it from the watchlist) keeps only the companies whose ticker is
one of those, up to 1,000. The other filters still apply, so a named stock below the minimum
price is not eligible on those days. Each name is matched against a company's latest ticker,
the one the Stocks pages show, so a company that traded under another symbol in the period is
found by its latest one. Comparisons against "the universe" then compare against the named
stocks. A list chosen today already knows which companies lasted and grew, so the run page marks
such a run *Hand-picked stocks*: it describes those stocks and is no evidence for the rule.

**From a screen.** *Test it in the Lab* on the Screener page makes a new algorithm,
`screen_<name>`, whose `signal` applies the screen's ranges, sector, industry and exchange on every
session with the Lab's fields (returns from `adj_close`, valuations from the market value at the
previous close over the trailing year filed before the session) and holds 21 sessions. Where the
screener's figure and the Lab's differ (revenue growth over 252 sessions rather than against the
filing a year earlier, volatility from simple returns), the code says what it computes. Its text
search and kind of stock are left to the universe settings.

## The rules every algorithm is held to

- **Entry:** the open of the session after the signal, if the stock is in the universe that
  morning and trades. One position per stock at a time: a signal while the stock is held is
  ignored; a new one may open the session after the exit.
- **Exit:** the first of: the close of the *hold*-th session; the stop (a gap through it fills
  at the open; touched intraday it fills at the stop); the target; your `exit_signal` (next
  open); the stock's last close if it stops trading. A stop and a target touched on the same
  day count as the stop.
- **Costs:** the platform's IBKR model on the real share count at your position size: commission
  and fees, the auction allowance at the open and close, the half-spread on stop and target
  fills. Every number is shown at 1× and 2× slippage; a result negative at 2× is marked fragile.
- **The book:** a fixed dollar amount a position and at most N open at once. When more signals
  come than there is room for, the Lab takes the highest scores (ranking mode) or the most
  traded stocks (signal mode) and lists the rest as skipped.
- **Over the average:** each trade is also measured against the equal-weight average of the
  universe over the same sessions, the figure the research reports.
- **Shorts** (*Side: Short*, `"entry": {"side": "short"}`): every signal sells short at the
  next open and buys back by the same rules mirrored, so the stop is above the entry and the
  target below. A trade gains what the price loses and pays the borrow fee (`book.borrow_rate`,
  1% a year unless set) on its value for each session it is open, with the costs of a sale to
  open and a purchase to close. Against the average it is measured as a short of the universe,
  and the book's SPY line sells SPY short with the money at stake. The Lab assumes every stock
  could be borrowed at that fee and ignores the short-sale price test and recalls: in small
  companies the fee is often far higher and some cannot be borrowed at all, so sweep
  `book.borrow_rate` before trusting a short.
- **Both sides** (*Side: Both*, ranking mode only): each day the Lab buys the N best-ranked free
  stocks and sells short N from the other end. *Max open positions* then applies to each side,
  the capital is both sides' slots, and the book's SPY line holds SPY at the net exposure (long
  value less short value). The trades table gains a side column, and the path after the signal
  is drawn as held, so a short's line rises when its price falls.

## Checks while you type

The Lab reads your code as you type (it never runs it to check it) and marks problems on the
line, with the count in the toolbar; click the count to go to the first one.

- **Errors** stop a run until they are fixed: a syntax error, no `signal(data)`, a `signal` or
  `exit_signal` that does not take one argument, a `SETTINGS` the Lab would refuse.
- **Warnings** do not: `data.<name>` that is not a field (with the nearest field named), a
  `shift` by a negative number or a centered rolling window (both read later days; the
  lookahead test would mark the run), an import of a helper module that is not in the library.

The server checks again when Run is pressed, so broken code never makes a run.

## History

Every save keeps the version before it (`lab/history/<name>/`, the last 200), and every run
keeps the exact code it ran. The **History** tab beside the editor lists the saved versions,
newest first; click one to see it and **Restore this version** to put it back in the editor
(⌘Z undoes that; Save keeps it). A helper module has the same History beside its editor.

## Helper modules (the library)

Functions several algorithms share go in a helper module: **Lab → Library → New helper
module**. A module called `helpers` is imported as `lab.helpers`:

```python
from lab.helpers import zscore


def signal(data):
    return zscore(data.returns.rolling(5).sum(), 60) > 2
```

Each run keeps a copy of the library as it was (`runs/<run_id>/pkg/lab/`), and its hash in the
manifest, so changing a module later never changes what an old run was. An error inside a
module names the module's line (`lab/helpers.py, line 7`).

## The settings panel

Beside the editor. A blank box keeps the value from your code's `SETTINGS`, or the Lab's default
when the code sets none; that value shows greyed in the box. A typed value overrides it for
this run and is remembered for this algorithm in this browser. Market cap is in $M, dollar
volume in $K, the stop and the target in %. Typing 0 for the stop, the target or the largest
market cap turns it off. **Reset** goes back to the code's values. The settings a run
used are kept with it; **Use its settings** (on a past run's Code tab) puts them back.

The periods are the research's: 2010–2017 to search, 2005–2009 and 2018–2022 to test, 2023 to
13 October as a check, or all of them. A custom period takes any dates from 2005-01-01 to
2023-10-13 (the last day a position may open; exits run on to 2023-11-08).

## Reading a result

- **Summary:** trades, the average and median trade after costs, the share that made money,
  the weekly t (the average of each week's trades over its spread; over 3 is the research's
  bar), years positive, the book's profit, worst drawdown and return on the money tied up.
- **Overview:** the summary; the book with a switch between its profit, its drawdown, its
  Sharpe over the year before each session and its open positions; profit and trades by sector;
  the best and worst stocks; profit by month; the spread of trade returns and how trades ended.
  The profit view also gives the book's beta to SPY and the correlation of their daily returns
  (`beta_spy`, `correlation_spy` in `summary.json`).
  - The profit view shows SPY two ways. *SPY all-in* puts the whole capital in SPY every day.
    *SPY matched* puts in SPY only the money the book had invested that day (open positions
    times the position size), so it is the fair comparison: a book that is a fifth invested
    should be judged against a fifth of SPY's moves on the same days.
  - **Against random picks** holds every trade the same simple way (next open to the close of
    the hold-th session, before costs, no stops or exit signals) and sets the average against
    500 draws of random stocks the book could have bought on the same days, and of the same
    stocks on random days of the period (`luck.json`). Beating the first says the rule picks
    stocks; beating the second says it picks moments. A run of thousands of trades uses 5,000
    of them, picked at random.
  - **After the signal** is the average split-adjusted move of the traded stocks from the close
    of the signal day, beside the universe's, from 20 sessions before to well past the exit,
    with a 95% band around the average excess. A line still rising at the exit says a longer
    hold had more to give; one that peaks before it says the hold is too long.
- **How the scores sorted the stocks** (ranking mode only): each day the stocks the book could
  have bought are split into tenths by score, and each tenth's return from the next open over
  the hold is set against that day's average; the rank correlation of score and return (IC) is
  taken each day, with a t-stat on days a hold apart so returns do not overlap, and by year.
  Before costs. A ranking that works rises steadily across the tenths and keeps a positive IC in
  most years (`factor.json`).
- **Compare** (two finished runs or more; the Workbench's Compare page also puts Lab runs beside backtests, from `book.parquet`, the book's profit on every session): the summary side by side with the difference, the
  settings that differ, both profit curves, and what changed in the code.
- **Stocks:** every stock that traded, best to worst or worst to best, with a search and a
  sector filter; every column sorts. *Profit* counts every trade at the position size (what
  the signal made on that stock); *In the book* counts only the trades the book had room for.
  Click a row for its trades; click the ticker for the stock page (its chart with every trade
  any run made in it, opened at the company that held the ticker on the trade date).
- **Trades:** every trade, sorted and filtered by stock and by whether the book took it;
  **Download all as CSV** for your own analysis.
- **Years**, and **Code**: the code and settings the run used.
- **A note** on any run: why you tried it and what you made of it, shown above the results and
  in the list of runs (`note.txt`). Writing one does not change the run or its trial count.
- **Runs of this algorithm**, with its **trial count**: the runs that got as far as computing
  signals (a run that stops on a syntax error is not a trial). Ten tries that each look at the
  same years make the best of them less trustworthy; hold the 2018–2022 test years back until
  the idea is settled.

One run goes at a time; **Cancel** stops it. **Run** while a run is going puts the new one in
the queue (up to 20; the top bar and the Lab's first page show what is going and waiting),
and it starts by itself when the runs before it end. The same code with the same settings is
not queued twice; if it has already finished, the Lab says so and runs it again only on a
second yes, since it would give the same result and add a trial. A run cancelled while it waits
is not a trial. The toolbar shows how the last run ended, and
when a run you started ends the page moves to its results. A run that stops on an error shows
it with the line of your code where it happened. A run stops by itself after 30 minutes
(`KINN_LAB_TIME_LIMIT`, in minutes, before starting the Workbench; 0 for no limit); a `try` in
your code cannot hold it.

## How big a run can be

A run holds about 40 bytes per stock per session before the fields your code adds. All years
(about 5,000 sessions with the warm-up) over a $50M-and-up universe (about 9,500 stocks) needs
about 2 GB plus what your code makes, and takes seconds. The Lab refuses a run that would need
more than 60% of the machine's memory and says how big it was; narrow the universe or the
period.

**The cache.** The first run of a universe and period reads the prices from the data store and
keeps them in `lab/cache/`; the next run with the same universe and period (whatever the code)
reads them from there, memory-mapped, as it does the trade counts, filing days, fundamentals
and SPY once read. A run over 2010–2017 goes from about 4 seconds to 1; all years over 9,500
stocks from 9 to 3. The cache holds at most 6 GB (`KINN_LAB_CACHE_GB`), dropping what was used
longest ago; a new data build starts it afresh. Deleting the folder is always safe.

How long each stage of a run took is in its `summary.json` (`timings`) and its `log.txt`.

## Sweeps

To see how much a result depends on one setting, pick it under **Sweep** in the settings panel
(hold, stop loss, take profit, max open positions, or stocks a day in ranking mode; for an
intraday rule the stop, the target and the position cap) and give 2 to
12 values (`5, 10, 20, 40`; `none` for no stop or target). Run then tries each value on the
**same signals and the same costs**, so only that setting changes, and the results show a bar
for each value and a table of every measure; this run's own value is marked.

**Each value counts as a trial** (and the run's own setting too, if it is not among them): ten
holds tried are ten trials, and the best of them is less trustworthy than any one alone. Prefer a
setting whose neighbours do nearly as well. From the terminal: `--sweep exit.hold_days=5,10,20`.

## The command line

The same runs without the page, from the repo folder:

```bash
uv run kinn lab list                                   # algorithms, trials, last result
uv run kinn lab run momentum_rank --period search      # an algorithm in the Lab folder
uv run kinn lab run ~/ideas/gap_fade.py --start 2012-01-03 --end 2016-12-30
uv run kinn lab run gap_fade --settings '{"exit": {"hold_days": 5, "stop_loss": 0.1}}'
uv run kinn lab selfcheck                              # every template on 2015, in a scratch folder
```

A run from the command line is saved, counted and shown on the page like any other. `selfcheck`
runs every template and a deliberate peek in a temporary folder (your algorithms and trial
counts are untouched) and says whether everything behaved: use it after an update.

## Where things are kept

`KINN_LAB_DIR` (default `lab/` beside the run store): `algorithms/<name>.py` (your files),
`library/<name>.py` (helper modules), `trash/` (deleted files, kept), `cache/` (prices between
runs), `runs/<run_id>/` (a copy of the code, the library and the settings run, progress, the
log, results: `summary.json`, `trades.parquet`, `by_stock.json`, `by_year.json`,
`equity.json` (with `spy_matched` from 2026-11-19), `path.json` and, in ranking mode,
`factor.json`, for a sweep `sweep.json` (from 2026-11-19), and `note.txt` if you wrote a
note on the run). Runs from
before 2026-11-19 have no signal path and show SPY all-in only; run them again to see both. Nothing in it is in git. Back the algorithms up, or move an idea that holds up into `strategies/` and the usual
protocol (`docs/NEW_STRATEGY.md`).
