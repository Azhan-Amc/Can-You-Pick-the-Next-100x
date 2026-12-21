"""
Step 0b-3 - Fix pairs whose quote currency was not recognised (quote = OTHER).

How it works
  A pair name is  COIN + QUOTE  (BTCPAX = BTC + PAX). The extra quote currencies below were
  found by the first dry run of this script. For each OTHER pair we strip the LONGEST matching
  quote from the end of the name (USDS before USD, BKRW before anything shorter).
  A split is accepted only if the coin name left over already appears in recognised pairs,
  so this script never invents new coins. Pairs that cannot be split stay OTHER and are
  listed so you can look at them.

What changes: the base/quote labels, and so a coin's last month if a coin kept trading
against one of these quotes after its USDT/BTC pairs ended.

Usage
  python fix_quotes.py            # dry run: prints what it would change, writes nothing
  python fix_quotes.py --apply    # saves a backup copy (.bak) once, then rewrites base/quote

After --apply, run summarize_coins.py (and summarize_universe.py) again.
If you ever run fetch_symbols.py again for new pairs, run this script again afterwards.
"""
import csv
import os
import shutil
import sys
from collections import defaultdict

from fetch_symbols import FIELDS, QUOTES

CSV_PATH = os.path.join("data", "binance_symbols_1d.csv")

# Quote currencies found by the first dry run (on top of the ones fetch_symbols.py knows).
EXTRA_QUOTES = [
    "BKRW", "BVND", "IDRT", "RLUSD", "GYEN", "USDS", "USD", "PAX", "UST", "VAI",
    "THB", "AED", "KZT", "SOL", "U",
]
ALL_QUOTES = sorted(set(QUOTES) | set(EXTRA_QUOTES), key=lambda q: (-len(q), q))  # longest first


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def infer_split(symbol, known_bases):
    """Return (base, quote): longest quote at the end whose leftover coin name is already known."""
    for q in ALL_QUOTES:
        if symbol.endswith(q) and len(symbol) > len(q):
            base = symbol[: -len(q)]
            if base in known_bases:
                return base, q
    return None


def resolve(rows):
    """
    Returns (resolved, unresolved):
      resolved   = list of (row, base, quote)
      unresolved = list of rows that stay OTHER
    """
    known_bases = {r["base"] for r in rows if r["quote"] != "OTHER"}
    resolved, unresolved = [], []
    for r in rows:
        if r["quote"] != "OTHER":
            continue
        split = infer_split(r["symbol"], known_bases)
        if split is None:
            unresolved.append(r)
        else:
            resolved.append((r, split[0], split[1]))
    return resolved, unresolved


def report(rows, resolved, unresolved):
    n_other = len(resolved) + len(unresolved)
    no_data = sum(1 for r in rows if r["quote"] == "OTHER" and int(r["n_months"]) == 0)
    print("## Step 0b-3 - pairs with an unrecognised quote currency")
    print(f"- Pairs with quote OTHER: {n_other} ({no_data} of them have no daily files)")
    print(f"- Matched to a known quote and a known coin name: {len(resolved)}")
    print(f"- Still unresolved: {len(unresolved)}")

    by_quote = defaultdict(list)
    for r, base, quote in resolved:
        by_quote[quote].append(r["symbol"])
    print("\n### Quote currencies assigned")
    print("| Quote | Pairs | Examples |")
    print("|---|---|---|")
    for quote, symbols in sorted(by_quote.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        print(f"| {quote} | {len(symbols)} | {', '.join(sorted(symbols)[:3])} |")

    print("\n### Unresolved pairs (need a human look)")
    if not unresolved:
        print("None.")
    else:
        print("| Pair | First month | Last month |")
        print("|---|---|---|")
        for r in sorted(unresolved, key=lambda r: r["symbol"]):
            print(f"| {r['symbol']} | {r['first_month'] or '-'} | {r['last_month'] or '-'} |")


def apply_changes(path, rows, resolved):
    backup = path + ".bak"
    if not os.path.exists(backup):
        shutil.copy(path, backup)
        print(f"\nBackup saved: {backup}")
    else:
        print(f"\nBackup already exists, left untouched: {backup}")
    new_split = {r["symbol"]: (base, quote) for r, base, quote in resolved}
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for r in rows:
            if r["symbol"] in new_split:
                r = dict(r)
                r["base"], r["quote"] = new_split[r["symbol"]]
            writer.writerow(r)
    os.replace(tmp, path)
    print(f"Rewrote {len(new_split)} rows in {path}. Now run summarize_coins.py again.")


def main(path=CSV_PATH, apply=False):
    rows = read_rows(path)
    if not rows:
        print("The CSV has no rows. Run fetch_symbols.py first.")
        return
    resolved, unresolved = resolve(rows)
    report(rows, resolved, unresolved)
    if not resolved:
        print("\nNothing to change.")
        return
    if apply:
        apply_changes(path, rows, resolved)
    else:
        print("\nDry run: nothing was changed. Run `python fix_quotes.py --apply` to save the changes.")


if __name__ == "__main__":
    main(apply="--apply" in sys.argv[1:])