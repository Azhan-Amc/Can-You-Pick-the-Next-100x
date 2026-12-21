"""
Step 3c-1, part 2 - Download hourly candles, but ONLY for the coin-days listed in data/step3c1_needed.csv.

What it does
  - Reads data/step3c1_needed.csv (made by step3c1_needed.py: symbol, date, month).
  - For each coin, downloads the monthly 1-hour files of the months it needs from data.binance.vision.
  - Keeps only the hours of the needed days and saves ONE file per coin:
      data/hourly/SYMBOL.csv   with columns: date, hour, open, high, low, close, quote_volume
    (hour = 0..23, UTC; quote_volume = traded value in USDT in that hour)
  - Prints a summary to paste into results_log.md: files found, missing months, bad rows, and how many needed days came back
    with all 24 hours.

THE LOCK: the needed list only holds days up to 2024-12-31, and this script refuses any month after 2024-12.

Usage
  python fetch_hourly.py 5     # trial: only the next 5 coins not yet downloaded
  python fetch_hourly.py       # everything (a few minutes; safe to stop and re-run)

Re-running skips coins whose file already holds every needed day, and retries the others.
Uses only the Python standard library.
"""
import csv
import io
import os
import sys
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from fetch_prices import fetch_bytes
from fetch_symbols import BUCKET_URL

NEEDED = os.path.join("data", "step3c1_needed.csv")
HOURLY_DIR = os.path.join("data", "hourly")
END_MONTH = "2024-12"  # LOCKED
MAX_WORKERS = 8
FIELDS = ["date", "hour", "open", "high", "low", "close", "quote_volume"]


def hourly_path(symbol, hourly_dir=HOURLY_DIR):
    return os.path.join(hourly_dir, symbol + ".csv")


def load_needed(path=NEEDED):
    """{symbol: {date string: month}}"""
    out = defaultdict(dict)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if r["month"] > END_MONTH:
                raise RuntimeError(f"{r['symbol']} {r['date']} is after {END_MONTH}: the locked period must not be used")
            out[r["symbol"]][r["date"]] = r["month"]
    return out


def parse_hour_zip(data, wanted_dates):
    """
    Read one monthly 1h zip. Returns (rows, n_bad): rows are (date, hour, open, high, low, close, quote_volume) as text, only for
    dates in wanted_dates. Handles files with or without a header line and timestamps in milliseconds or microseconds.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = z.read(z.namelist()[0]).decode("utf-8")
    rows, bad = [], 0
    for fields in csv.reader(io.StringIO(text)):
        if not fields or fields[0].strip().lower() == "open_time":
            continue
        try:
            t = int(fields[0])
            if t >= 10 ** 14:
                t //= 1000
            dt = datetime.fromtimestamp(t // 1000, tz=timezone.utc)
            o, h, l, c, qv = (float(fields[i]) for i in (1, 2, 3, 4, 7))
            if min(o, h, l, c) <= 0 or qv < 0 or h < max(o, c) * (1 - 1e-9):
                raise ValueError("bad candle")
        except Exception:
            bad += 1
            continue
        d = dt.strftime("%Y-%m-%d")
        if d in wanted_dates:
            rows.append((d, dt.hour, fields[1], fields[2], fields[3], fields[4], fields[7]))
    return rows, bad


def complete_days(path):
    """Set of dates in a saved file that have all 24 hours."""
    if not os.path.exists(path):
        return set()
    cnt = defaultdict(set)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            cnt[r["date"]].add(int(r["hour"]))
    return {d for d, hrs in cnt.items() if len(hrs) == 24}


def download_symbol(symbol, days, hourly_dir=HOURLY_DIR, fetch=None):
    """Download the months a coin needs and save its file. Returns (n_days_complete, n_missing_months, n_bad_rows)."""
    fetch = fetch or fetch_bytes
    by_key, missing, bad_total = {}, 0, 0
    for month in sorted(set(days.values())):
        url = f"{BUCKET_URL}/data/spot/monthly/klines/{symbol}/1h/{symbol}-1h-{month}.zip"
        data = fetch(url)
        if data is None:
            missing += 1
            continue
        wanted = {d for d, m in days.items() if m == month}
        rows, bad = parse_hour_zip(data, wanted)
        bad_total += bad
        for r in rows:
            by_key[(r[0], r[1])] = r
    os.makedirs(hourly_dir, exist_ok=True)
    path = hourly_path(symbol, hourly_dir)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for k in sorted(by_key):
            w.writerow(by_key[k])
    os.replace(tmp, path)
    return len(complete_days(path) & set(days)), missing, bad_total


def main(limit=None, needed_path=NEEDED, hourly_dir=HOURLY_DIR):
    if not os.path.exists(needed_path):
        print(f"{needed_path} not found. Run step3c1_needed.py first.")
        return
    needed = load_needed(needed_path)
    todo = [s for s in sorted(needed) if not set(needed[s]) <= complete_days(hourly_path(s, hourly_dir))]
    total_days = sum(len(v) for v in needed.values())
    print(f"{len(needed)} coins, {total_days} coin-days needed; {len(todo)} coins still to download.")
    if limit:
        todo = todo[:limit]
    done, failed = {}, {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(download_symbol, s, needed[s], hourly_dir): s for s in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            s = futs[fut]
            try:
                done[s] = fut.result()
            except Exception as e:
                failed[s] = str(e)
            if i % 20 == 0 or i == len(futs):
                print(f"  {i}/{len(futs)} coins")
    got = sum(len(complete_days(hourly_path(s, hourly_dir)) & set(needed[s])) for s in needed)
    print("\n## Step 3c-1 part 2 - hourly download summary")
    print(f"- Coins downloaded this run: {len(done)}. Failed: {len(failed)}.")
    print(f"- Missing monthly files this run: {sum(v[1] for v in done.values())}. Unreadable or bad rows: {sum(v[2] for v in done.values())}.")
    print(f"- Needed coin-days with all 24 hours on disk (all coins): {got} of {total_days}.")
    for s, e in sorted(failed.items())[:20]:
        print(f"  FAILED {s}: {e}")
    if failed:
        print("Run the same command again to retry the failed coins.")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    main(int(arg) if arg else None)
