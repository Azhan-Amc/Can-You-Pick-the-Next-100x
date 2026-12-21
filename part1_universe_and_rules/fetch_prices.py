"""
Step 2a - Download daily prices for the study universe.

What it does
  - Reads data/binance_symbols_1d.csv (made by fetch_symbols.py, fixed by fix_quotes.py).
  - Keeps USDT pairs only, minus leveraged tokens and stablecoin/fiat bases.
  - For each pair, downloads its monthly daily-candle files and saves ONE file:
      data/prices/SYMBOL.csv   with columns: date, open, high, low, close, quote_volume
    (quote_volume = traded value in USDT that day, useful later as a liquidity measure)
  - Writes data/prices_manifest.csv (one row per pair: dates, rows, missing months)
    and prints a summary you can paste into results_log.md.

THE LOCK: END_MONTH below is 2024-12, so nothing from 2025 or later is ever downloaded.
That keeps the locked final test period (2025-01 to 2026-09) out of reach while we build.
Do not change END_MONTH. Changing it is a protocol change and must be written in protocol.md first.

Usage
  python fetch_prices.py 5     # trial: only the next 5 pairs not yet downloaded
  python fetch_prices.py       # everything (several minutes; safe to stop and re-run)

Re-running skips pairs that already have a file and retries the ones that failed.
Uses only the Python standard library.
"""
import csv
import io
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from fetch_symbols import BUCKET_URL
from summarize_coins import NOT_PROJECTS
from summarize_universe import leveraged_symbols, load_rows

SYMBOLS_CSV = os.path.join("data", "binance_symbols_1d.csv")
PRICE_DIR = os.path.join("data", "prices")
MANIFEST = os.path.join("data", "prices_manifest.csv")

END_MONTH = "2024-12"  # LOCKED, see the note at the top
MAX_WORKERS = 8
PRICE_FIELDS = ["date", "open", "high", "low", "close", "quote_volume"]
MANIFEST_FIELDS = ["symbol", "base", "first_date", "last_date", "n_rows", "n_missing_months"]


def month_list(first, last):
    """'2020-11', '2021-02' -> ['2020-11', '2020-12', '2021-01', '2021-02']."""
    y, m = map(int, first.split("-"))
    ye, me = map(int, last.split("-"))
    out = []
    while (y, m) <= (ye, me):
        out.append(f"{y}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def price_path(symbol):
    return os.path.join(PRICE_DIR, symbol + ".csv")


def build_plan(rows):
    """Returns (pairs to download, number of pairs skipped because they only start after END_MONTH)."""
    with_data = [r for r in rows if r["n_months"] > 0]
    flagged = leveraged_symbols(with_data)
    plan, after_lock = [], 0
    for r in with_data:
        if r["quote"] != "USDT" or r["symbol"] in flagged or r["base"] in NOT_PROJECTS:
            continue
        if r["first_month"] > END_MONTH:
            after_lock += 1
            continue
        plan.append(r)
    plan.sort(key=lambda r: r["symbol"])
    return plan, after_lock


def fetch_bytes(url, retries=4):
    """Download a URL. Returns None if the file does not exist (a missing month)."""
    last_error = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "crypto-universe-audit/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):  # the archive answers one of these for a file that is not there
                return None
            last_error = e
        except Exception as e:  # network problem: wait and try again
            last_error = e
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} tries: {url} ({last_error})")


def parse_month_zip(data):
    """
    Read one monthly zip. Returns (rows, n_bad) where each row is
    (date, open, high, low, close, quote_volume) as the original text.
    Handles files with or without a header line and timestamps in milliseconds or microseconds.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = z.read(z.namelist()[0]).decode("utf-8")
    rows, bad = [], 0
    for fields in csv.reader(io.StringIO(text)):
        if not fields:
            continue
        if fields[0].strip().lower() == "open_time":
            continue  # header line
        try:
            t = int(fields[0])
            if t >= 10 ** 14:  # microseconds
                t //= 1000
            date = datetime.fromtimestamp(t // 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            o, h, l, c, qv = (float(fields[i]) for i in (1, 2, 3, 4, 7))
            if min(o, h, l, c) <= 0 or qv < 0:
                raise ValueError("non-positive price")
        except Exception:
            bad += 1
            continue
        rows.append((date, fields[1], fields[2], fields[3], fields[4], fields[7]))
    return rows, bad


def download_pair(r):
    """Download every month for one pair and save its CSV. Returns (n_rows, n_missing_months, n_bad_rows)."""
    symbol = r["symbol"]
    months = month_list(r["first_month"], min(r["last_month"], END_MONTH))
    by_date, missing, bad_total = {}, 0, 0
    for m in months:
        url = f"{BUCKET_URL}/data/spot/monthly/klines/{symbol}/1d/{symbol}-1d-{m}.zip"
        data = fetch_bytes(url)
        if data is None:
            missing += 1
            continue
        rows, bad = parse_month_zip(data)
        bad_total += bad
        for row in rows:
            by_date[row[0]] = row
    if not by_date:
        raise RuntimeError("no month files found")
    tmp = price_path(symbol) + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(PRICE_FIELDS)
        for d in sorted(by_date):
            w.writerow(by_date[d])
    os.replace(tmp, price_path(symbol))
    return len(by_date), missing, bad_total


def read_price_dates(symbol):
    with open(price_path(symbol), newline="") as f:
        return [row["date"] for row in csv.DictReader(f)]


def build_manifest(plan):
    """Scan the saved files and write the manifest. Returns the list of manifest rows."""
    out = []
    for r in plan:
        if not os.path.exists(price_path(r["symbol"])):
            continue
        dates = read_price_dates(r["symbol"])
        have_months = {d[:7] for d in dates}
        expected = month_list(r["first_month"], min(r["last_month"], END_MONTH))
        out.append({"symbol": r["symbol"], "base": r["base"], "first_date": dates[0],
                    "last_date": dates[-1], "n_rows": len(dates),
                    "n_missing_months": sum(1 for m in expected if m not in have_months)})
    with open(MANIFEST, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(out)
    return out


def print_summary(plan, after_lock, manifest, failed, bad_rows):
    print("\n## Step 2a - price download summary")
    print(f"- Pairs in the study universe (USDT, no leveraged, no stablecoin base, starting by {END_MONTH}): {len(plan)}")
    print(f"- Skipped because they only start after {END_MONTH}: {after_lock}")
    print(f"- Price files on disk: {len(manifest)} of {len(plan)}")
    print(f"- Failed in this run: {len(failed)}" + (f" ({', '.join(sorted(failed)[:10])})" if failed else ""))
    print(f"- Unreadable rows skipped in this run: {bad_rows}")
    if manifest:
        total = sum(int(m["n_rows"]) for m in manifest)
        print(f"- Total daily rows: {total}")
        print(f"- Earliest date: {min(m['first_date'] for m in manifest)}, latest date: {max(m['last_date'] for m in manifest)}")
        gappy = [m for m in manifest if int(m["n_missing_months"]) > 0]
        print(f"- Pairs with at least one missing month: {len(gappy)}")
        btc = [m for m in manifest if m["symbol"] == "BTCUSDT"]
        if btc:
            print(f"- Check, BTCUSDT: {btc[0]['first_date']} to {btc[0]['last_date']}, {btc[0]['n_rows']} rows")
    if len(manifest) < len(plan):
        print("\nSome pairs are not downloaded yet. Run `python fetch_prices.py` again to continue or retry.")


def main(limit=None):
    rows = load_rows(SYMBOLS_CSV)
    plan, after_lock = build_plan(rows)
    os.makedirs(PRICE_DIR, exist_ok=True)
    todo = [r for r in plan if not os.path.exists(price_path(r["symbol"]))]
    if limit is not None:
        todo = todo[:limit]
    print(f"Study universe: {len(plan)} pairs | already downloaded: {len(plan) - len([r for r in plan if not os.path.exists(price_path(r['symbol']))])} | to download now: {len(todo)}")

    failed, bad_rows = [], 0
    if todo:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(download_pair, r): r["symbol"] for r in todo}
            for i, fut in enumerate(as_completed(futures), 1):
                symbol = futures[fut]
                try:
                    bad_rows += fut.result()[2]
                except Exception as e:
                    failed.append(symbol)
                    print(f"  FAILED {symbol}: {e}")
                if i % 25 == 0:
                    print(f"  {i}/{len(todo)} done")
    manifest = build_manifest(plan)
    print_summary(plan, after_lock, manifest, failed, bad_rows)


if __name__ == "__main__":
    main(limit=int(sys.argv[1]) if len(sys.argv) > 1 else None)