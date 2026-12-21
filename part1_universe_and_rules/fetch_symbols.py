"""
Step 0a - Which spot trading pairs exist in the Binance public data archive,
and when does each one's daily data start and end?

What it does
  - Reads public file LISTINGS from data.binance.vision (no API key, no price files downloaded).
  - For every pair, finds the first and last month that has a daily-candle file.
  - Writes one row per pair to data/binance_symbols_1d.csv.

Columns: symbol, base, quote, first_month, last_month, n_months, has_gap

Usage
  python fetch_symbols.py          # full run (can take several minutes)
  python fetch_symbols.py 20       # trial run on the first 20 missing pairs only

Safe to stop and re-run: pairs already in the CSV are skipped,
and pairs that failed are simply retried on the next run.
Uses only the Python standard library (no installs needed).
"""
import csv
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

BUCKET_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
SYMBOLS_PREFIX = "data/spot/monthly/klines/"
OUT_PATH = os.path.join("data", "binance_symbols_1d.csv")
MAX_WORKERS = 8
FIELDS = ["symbol", "base", "quote", "first_month", "last_month", "n_months", "has_gap"]

# Known quote currencies. Anything else is labelled OTHER (we can add more after seeing the output).
_QUOTES = [
    "USDT", "USDC", "BUSD", "FDUSD", "TUSD", "USDP", "USD1", "USDE", "DAI", "AEUR", "EURI",
    "BTC", "ETH", "BNB", "XRP", "TRX", "DOGE", "DOT",
    "TRY", "EUR", "GBP", "BRL", "AUD", "RUB", "ZAR", "NGN", "UAH", "IDR", "PLN", "RON",
    "ARS", "JPY", "MXN", "CZK", "COP",
]
QUOTES = sorted(_QUOTES, key=len, reverse=True)  # longest first, so FDUSD is tried before USD-like endings


def fetch_text(url, retries=4):
    """Download a URL as text, retrying a few times on network hiccups."""
    last_error = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "crypto-universe-audit/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except Exception as e:  # any network problem: wait, then try again
            last_error = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} tries: {url} ({last_error})")


def parse_xml(text):
    """Parse an S3 listing and strip the XML namespace so tags are plain names."""
    root = ET.fromstring(text)
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def list_all(prefix):
    """
    List everything directly under `prefix` (one folder level), following pages.
    Returns (sub_folders, file_keys).
    """
    folders, keys = [], []
    marker = ""
    while True:
        params = {"delimiter": "/", "prefix": prefix}
        if marker:
            params["marker"] = marker
        root = parse_xml(fetch_text(BUCKET_URL + "?" + urllib.parse.urlencode(params)))
        page_folders = [p.findtext("Prefix") for p in root.findall("CommonPrefixes")]
        page_keys = [c.findtext("Key") for c in root.findall("Contents")]
        folders.extend(page_folders)
        keys.extend(page_keys)
        if root.findtext("IsTruncated") != "true":
            return folders, keys
        next_marker = root.findtext("NextMarker")
        if not next_marker:
            everything = page_folders + page_keys
            if not everything:
                raise RuntimeError(f"listing says truncated but returned nothing: {prefix}")
            next_marker = max(everything)
        if next_marker == marker:
            raise RuntimeError(f"listing is stuck on the same page: {prefix}")
        marker = next_marker


def list_symbols():
    """All pair names in the archive, e.g. BTCUSDT."""
    folders, _ = list_all(SYMBOLS_PREFIX)
    return sorted(p[len(SYMBOLS_PREFIX):].strip("/") for p in folders)


def split_symbol(symbol):
    """Split BTCUSDT into ('BTC', 'USDT'). Unknown quote -> (symbol, 'OTHER')."""
    for q in QUOTES:
        if symbol.endswith(q) and len(symbol) > len(q):
            return symbol[: -len(q)], q
    return symbol, "OTHER"


def month_index(month):
    """'2019-03' -> a number we can subtract to count months."""
    year, mon = month.split("-")
    return int(year) * 12 + int(mon)


def summarize_symbol(symbol):
    """One CSV row: when does this pair's daily data start and end?"""
    _, keys = list_all(f"{SYMBOLS_PREFIX}{symbol}/1d/")
    months = []
    for k in keys:
        m = re.search(r"-(\d{4}-\d{2})\.zip$", k)  # ignores the .CHECKSUM files
        if m:
            months.append(m.group(1))
    months = sorted(set(months))
    base, quote = split_symbol(symbol)
    if not months:
        return {"symbol": symbol, "base": base, "quote": quote, "first_month": "",
                "last_month": "", "n_months": 0, "has_gap": False}
    span = month_index(months[-1]) - month_index(months[0]) + 1
    return {"symbol": symbol, "base": base, "quote": quote, "first_month": months[0],
            "last_month": months[-1], "n_months": len(months), "has_gap": len(months) != span}


def load_done(path):
    """Symbols already saved in the CSV (so a re-run skips them)."""
    if not os.path.exists(path):
        return set()
    with open(path, newline="") as f:
        return {row["symbol"] for row in csv.DictReader(f)}


def main(out_path=OUT_PATH, limit=None):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    symbols = list_symbols()
    done = load_done(out_path)
    todo = [s for s in symbols if s not in done]
    if limit is not None:
        todo = todo[:limit]
    print(f"Pairs in archive: {len(symbols)} | already saved: {len(done)} | to fetch now: {len(todo)}")
    if not todo:
        print("Nothing to do.")
        return

    new_file = not os.path.exists(out_path) or os.path.getsize(out_path) == 0
    failed = []
    with open(out_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(summarize_symbol, s): s for s in todo}
            for i, fut in enumerate(as_completed(futures), 1):
                symbol = futures[fut]
                try:
                    writer.writerow(fut.result())
                    f.flush()
                except Exception as e:
                    failed.append(symbol)
                    print(f"  FAILED {symbol}: {e}")
                if i % 100 == 0:
                    print(f"  {i}/{len(todo)} done")

    print(f"Finished. Saved {len(todo) - len(failed)} pairs to {out_path}.")
    if failed:
        print(f"{len(failed)} pairs failed. Run the script again to retry only those.")


if __name__ == "__main__":
    trial_limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    main(limit=trial_limit)