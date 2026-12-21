"""
Step 0b - Read data/binance_symbols_1d.csv and answer, with no network:
  1. How many pairs had data in each year?
  2. Of the pairs that existed in year Y, what share have since stopped trading?
     (That share is how much a "survivors only" dataset would be missing.)

Prints markdown tables you can paste straight into results_log.md.
Nothing is filtered out of the main table. A second table repeats it without
leveraged tokens (like BTCUP/BTCDOWN) so you can see how much they change the picture.

Usage
  python summarize_universe.py
  python summarize_universe.py path/to/other.csv
"""
import csv
import sys
from collections import defaultdict

CSV_PATH = "data/binance_symbols_1d.csv"
LEVERAGED_SUFFIXES = ("UP", "DOWN", "BULL", "BEAR")


def load_rows(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            r["n_months"] = int(r["n_months"])
            rows.append(r)
    return rows


def leveraged_symbols(rows):
    """
    Flag leveraged tokens: base ends in UP/DOWN/BULL/BEAR AND the base without that
    ending is itself a pair (BTCUPUSDT is flagged because BTCUSDT exists; JUPUSDT is not
    because JUSDT does not).
    """
    all_symbols = {r["symbol"] for r in rows}
    flagged = set()
    for r in rows:
        if r["quote"] == "OTHER":
            continue
        for suffix in LEVERAGED_SUFFIXES:
            if r["base"].endswith(suffix) and len(r["base"]) > len(suffix):
                if (r["base"][: -len(suffix)] + r["quote"]) in all_symbols:
                    flagged.add(r["symbol"])
                    break
    return flagged


def year_table(rows, ref_month):
    """One tuple per year: (year, pairs with data, newly listed, ended that year, ended by now, % ended by now)."""
    first_year = min(int(r["first_month"][:4]) for r in rows)
    ref_year = int(ref_month[:4])
    table = []
    for y in range(first_year, ref_year + 1):
        with_data = [r for r in rows if int(r["first_month"][:4]) <= y <= int(r["last_month"][:4])]
        listed = sum(1 for r in with_data if int(r["first_month"][:4]) == y)
        ended_in_year = sum(1 for r in with_data
                            if int(r["last_month"][:4]) == y and r["last_month"] < ref_month)
        ended_by_now = sum(1 for r in with_data if r["last_month"] < ref_month)
        pct = 100.0 * ended_by_now / len(with_data) if with_data else 0.0
        table.append((y, len(with_data), listed, ended_in_year, ended_by_now, pct))
    return table


def print_year_table(title, rows, ref_month):
    print(f"\n### {title}")
    print("| Year | Pairs with data | Newly listed | Ended that year | Of these, ended by now | % ended by now |")
    print("|---|---|---|---|---|---|")
    for y, n, listed, ended_in, ended_now, pct in year_table(rows, ref_month):
        print(f"| {y} | {n} | {listed} | {ended_in} | {ended_now} | {pct:.1f}% |")


def print_quote_table(rows, ref_month):
    groups = defaultdict(lambda: [0, 0])  # group -> [total, ended]
    for r in rows:
        group = r["quote"] if r["quote"] in ("USDT", "BTC") else "all other quotes"
        groups[group][0] += 1
        if r["last_month"] < ref_month:
            groups[group][1] += 1
    print("\n### By quote currency (pairs with data, all years)")
    print("| Quote | Pairs | Ended | % ended |")
    print("|---|---|---|---|")
    for group in ("USDT", "BTC", "all other quotes"):
        total, ended = groups.get(group, [0, 0])
        pct = 100.0 * ended / total if total else 0.0
        print(f"| {group} | {total} | {ended} | {pct:.1f}% |")


def main(path=CSV_PATH):
    rows = load_rows(path)
    if not rows:
        print("The CSV has no rows. Run fetch_symbols.py first.")
        return
    no_data = [r for r in rows if r["n_months"] == 0]
    with_months = [r for r in rows if r["n_months"] > 0]
    if not with_months:
        print("No pair has any daily data listed.")
        return
    ref_month = max(r["last_month"] for r in with_months)
    gap_count = sum(1 for r in with_months if r["has_gap"] == "True")
    flagged = leveraged_symbols(with_months)
    no_lev = [r for r in with_months if r["symbol"] not in flagged]

    print("## Step 0 - universe audit (Binance public data archive, daily candles)")
    print(f"- Pairs in CSV: {len(rows)} ({len(no_data)} with no daily files, {len(with_months)} with data)")
    print(f"- Latest month in the archive (used as 'today'): {ref_month}")
    print(f"- A pair counts as 'ended' if its last monthly file is before {ref_month}")
    print(f"- Pairs with a gap in their months: {gap_count}")
    print(f"- Leveraged tokens flagged: {len(flagged)}")

    print_year_table("All pairs", with_months, ref_month)
    print_year_table("Excluding flagged leveraged tokens", no_lev, ref_month)
    print_quote_table(with_months, ref_month)

    print("\nReminders: a pair ending is not always a coin dying (renames, migrations, quote changes),")
    print("and the same pair name can be reused by a different asset. Step 0c will check price continuity.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else CSV_PATH)