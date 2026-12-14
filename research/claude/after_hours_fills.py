"""strategies/after_hours/FILLS.md: the after-hours long's fills against the NBBO and trades.

uv run python research/claude/after_hours_fills.py plan <run_id of the fills_sample run>
    (owner) uv run python tools/owner/download_quotes.py \
        <data>/quotes_sample/after_hours_long/windows.csv
uv run python research/claude/after_hours_fills.py measure
"""

from __future__ import annotations

import csv
import gzip
import json
import random
import sys
from datetime import date

import numpy as np
import pyarrow.parquet as pq

from kinn.core.settings import load_settings
from kinn.data import quotes, seal

NAME = "after_hours_long"
SAMPLE, SEED = 200, 0
OPEN_CROSS = {17, 25}
SECOND = 1_000_000_000
THIN = 5000.0
ORDER = 2000.0
FIELDS = [*quotes.WINDOW_FIELDS, "side", "signal_day", "paid", "tier"]


def tier(adv: float) -> float:
    return 0.0025 if adv < 1e6 else 0.0010 if adv < 1e7 else 0.0005 if adv < 1e8 else 0.0002


def folder():
    return load_settings().data_dir / "quotes_sample" / NAME


def plan(run_id: str) -> None:
    settings = load_settings()
    trades = pq.read_table(settings.runs_dir / run_id / "trades.parquet").to_pylist()
    latest = max(t["next_day"] for t in trades)
    seal.check_range(latest, latest, source="after-hours fill sample plan")
    picked = random.Random(SEED).sample(trades, min(SAMPLE, len(trades)))
    rows = []
    for t in sorted(picked, key=lambda t: (t["day"], t["symbol"])):
        common = {"symbol": t["symbol"], "adv20_prev": t["adv"], "paid": t["paid"],
                  "tier": tier(t["adv"]), "signal_day": t["day"].isoformat(),
                  "bucket": "thin" if t["entry_dollars"] < THIN else "not thin",
                  "period": str(t["day"].year)}  # fmt: skip
        rows.append({**common, "side": "entry", "day": t["day"], "entry_price": t["paid"],
                     "signal_minute": t["reading_minute"], "entry_minute": t["entry_minute"],
                     "start_ns": quotes.minute_ns(t["day"], t["reading_minute"] - 10),
                     "entry_ns": quotes.minute_ns(t["day"], t["reading_minute"]),
                     "end_ns": quotes.minute_ns(t["day"], t["entry_minute"] + 2)})  # fmt: skip
        rows.append({**common, "side": "exit", "day": t["next_day"], "entry_price": 0.0,
                     "signal_minute": 570, "entry_minute": 570,
                     "start_ns": quotes.minute_ns(t["next_day"], 565),
                     "entry_ns": quotes.minute_ns(t["next_day"], 570),
                     "end_ns": quotes.minute_ns(t["next_day"], 572)})  # fmt: skip
    out = folder()
    out.mkdir(parents=True, exist_ok=True)
    with (out / "windows.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    thin = sum(r["bucket"] == "thin" for r in rows if r["side"] == "entry")
    print(f"{len(picked)} entries ({thin} thin) of {len(trades)}; {len(rows)} windows: "
          f"{out / 'windows.csv'}")  # fmt: skip


def read(path) -> list[dict]:
    if not path.exists():
        return []
    with gzip.open(path, "rt") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def quote_at(rows: list[dict], when: int) -> tuple[float, float, float] | None:
    """The last two-sided, uncrossed national quote at or before ``when``: bid, ask, ask size."""
    best = None
    for q in rows:
        if q["sip_timestamp"] > when:
            break
        bid, ask = q.get("bid_price") or 0, q.get("ask_price") or 0
        if bid > 0 and ask > bid:
            best = (bid, ask, float(q.get("ask_size") or 0))
    return best


def measure() -> None:
    settings = load_settings()
    raw = settings.raw_dir / "massive" / "quotes_sample" / NAME
    with (folder() / "windows.csv").open() as handle:
        windows = list(csv.DictReader(handle))
    entries, exits = [], []
    for w in windows:
        day = date.fromisoformat(w["day"])
        nbbo = sorted(read(quotes.sample_file(raw, "quotes", day, w["symbol"])),
                      key=lambda q: q["sip_timestamp"])  # fmt: skip
        if w["side"] == "entry":
            q = quote_at(nbbo, int(w["entry_ns"]))
            paid = float(w["paid"])
            entries.append({"thin": w["bucket"] == "thin", "quoted": q is not None,
                            "cost": None if q is None else q[1] / paid - 1,
                            "spread": None if q is None else (q[1] - q[0]) / ((q[1] + q[0]) / 2),
                            "deep": None if q is None else q[1] * q[2] >= ORDER})  # fmt: skip
        else:
            trades = read(quotes.sample_file(raw, "trades", day, w["symbol"]))
            cross = [t for t in trades if OPEN_CROSS & set(t.get("conditions") or [])]
            cross.sort(key=lambda t: -t["size"])
            q = quote_at(nbbo, int(w["entry_ns"]) + 30 * SECOND)
            mid = None if q is None else (q[0] + q[1]) / 2
            exits.append({"thin": w["bucket"] == "thin", "cross": bool(cross),
                          "vs_mid": cross[0]["price"] / mid - 1 if cross and mid else None,
                          "tier": float(w["tier"])})  # fmt: skip
    report(entries, exits)


def share(flags) -> float:
    flags = list(flags)
    return float(np.mean(flags)) if flags else float("nan")


def report(entries: list[dict], exits: list[dict]) -> None:
    out = {}
    for label, keep in (("all", lambda r: True), ("thin", lambda r: r["thin"]),
                        ("not thin", lambda r: not r["thin"])):  # fmt: skip
        e = [r for r in entries if keep(r)]
        x = [r for r in exits if keep(r)]
        costs = np.array([r["cost"] for r in e if r["cost"] is not None])
        spreads = np.array([r["spread"] for r in e if r["spread"] is not None])
        gaps = [(r["vs_mid"], r["tier"]) for r in x if r["vs_mid"] is not None]
        out[label] = {
            "entries": len(e), "quoted": share(r["quoted"] for r in e),
            "cost_mean": float(costs.mean()) if len(costs) else None,
            "cost_median": float(np.median(costs)) if len(costs) else None,
            "spread_median": float(np.median(spreads)) if len(spreads) else None,
            "deep": share(r["deep"] for r in e if r["deep"] is not None),
            "exits": len(x), "cross": share(r["cross"] for r in x),
            "cross_vs_mid_mean": float(np.mean([g for g, _ in gaps])) if gaps else None,
            "allowance_mean": float(np.mean([t for _, t in gaps])) if gaps else None,
        }  # fmt: skip
    a = out["all"]
    bars = {
        "quote at the reading in 90%+": a["quoted"] >= 0.90,
        "entry cost mean <= +0.50%": a["cost_mean"] is not None and a["cost_mean"] <= 0.005,
        "entry cost median <= 0": a["cost_median"] is not None and a["cost_median"] <= 0,
        "opening cross in 90%+": a["cross"] >= 0.90,
        "cross within the allowance": a["cross_vs_mid_mean"] is not None
        and a["cross_vs_mid_mean"] >= -a["allowance_mean"],
    }
    out["bars"] = bars
    out["verdict"] = "fills confirmed" if all(bars.values()) else "re-price the holdout"
    (folder() / "result.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(sys.argv[2])
    else:
        measure()
