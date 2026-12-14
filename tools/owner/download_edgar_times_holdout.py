"""OWNER-ONLY: download the minute the SEC accepted every results 8-K filed in the holdout.

Run it yourself on the Mac, once, before the holdout runs of closing_bids and after_hours
(their HOLDOUT.md). It needs the owner's KINN_UNSEAL_TOKEN, like every step that reads the
holdout, and the unseal is logged. The SEC asks who is calling:

    export SEC_USER_AGENT="Your Name you@example.com"
    uv run python tools/owner/download_edgar_times_holdout.py

What it does: fetches the SEC's nightly bulk file of every filer's filing list
(`submissions.zip`, about 1.5 GB) to a temporary folder, keeps the 8-Ks that carry item 2.02
(results) filed on or after the seal (2023-11-09), writes them into the holdout folder
(`<data>/holdout/sec/8k_results.jsonl.gz`, beside the unsealed build, never into the raw or
research data) with a small manifest, and deletes the bulk file. It is the same reading as
`download_edgar_times.py`, which keeps the rows before the seal; that file is not touched.
"""

from __future__ import annotations

import gzip
import importlib.util
import json
import os
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

from kinn.core.settings import HOLDOUT_START, load_settings
from kinn.data import holdout

_spec = importlib.util.spec_from_file_location(
    "download_edgar_times", Path(__file__).with_name("download_edgar_times.py")
)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

FILE, MANIFEST = "8k_results.jsonl.gz", "8k_results.manifest.json"
RESULTS = "2.02"


def after_seal(day: date) -> bool:
    return day >= HOLDOUT_START


def results(rows):
    """The rows that are results 8-Ks (item 2.02), amendments excluded as in the research."""
    for row in rows:
        if row["form"] == "8-K" and RESULTS in (row["items"] or "").split(","):
            yield row


def target(settings) -> Path:
    return holdout.folder(settings) / "sec"


def main() -> None:
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if "@" not in agent:
        raise SystemExit('set SEC_USER_AGENT="Your Name you@example.com" (the SEC requires it)')
    settings = load_settings()
    holdout.authorise(settings, "download the holdout's results 8-K times")
    out = target(settings)
    out.mkdir(parents=True, exist_ok=True)
    path = out / FILE
    if path.exists():
        raise SystemExit(f"{path} is already there; delete it first to download again")
    with tempfile.TemporaryDirectory() as scratch:
        archive = Path(scratch) / "submissions.zip"
        print("downloading the SEC's bulk file (about 1.5 GB)", flush=True)
        base.download(f"https://{base.HOST}{base.ROUTE}", agent, archive)
        print("reading it", flush=True)
        count, first, last = 0, None, None
        tmp = Path(str(path) + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as handle:
            for row in results(base.extract(archive, base.FORMS, after_seal)):
                handle.write(json.dumps(row, separators=(",", ":")) + "\n")
                count += 1
                first = row["filed"] if first is None or row["filed"] < first else first
                last = row["filed"] if last is None or row["filed"] > last else last
    if not count:
        tmp.unlink(missing_ok=True)
        raise SystemExit("no rows were found; the bulk file's layout may have changed")
    os.replace(tmp, path)
    manifest = {"source": f"https://{base.HOST}{base.ROUTE}",
                "downloaded": datetime.now(UTC).isoformat(), "rows": count,
                "first_filed": first, "last_filed": last, "forms": ["8-K"], "items": [RESULTS],
                "filed_from": HOLDOUT_START.isoformat()}  # fmt: skip
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{count:,} results 8-Ks from {first} to {last} written to {path}")


if __name__ == "__main__":
    main()
