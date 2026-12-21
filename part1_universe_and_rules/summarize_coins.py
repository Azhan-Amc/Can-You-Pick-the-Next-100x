"""
Step 0b-2 - Same audit as summarize_universe.py, but one row per COIN (base asset)
instead of one row per trading pair. No network needed.

Why: a pair ending is not always a coin dying. When Binance retired BTC-quoted or
BUSD-quoted pairs, the coin often kept trading against USDT. A coin counts as
"ended" here only when ALL of its pairs have ended.

A coin's first month = earliest first month of any of its pairs.
A coin's last month  = latest last month of any of its pairs.

Left out of the coin counts (the numbers are printed so nothing disappears silently):
  - leveraged tokens (same rule as before)
  - pairs whose quote currency was not recognised (quote = OTHER)
  - bases that are money, not projects (stablecoins and fiat currencies, see NOT_PROJECTS)

Usage
  python summarize_coins.py
  python summarize_coins.py path/to/other.csv
"""
import sys

from summarize_universe import leveraged_symbols, load_rows

CSV_PATH = "data/binance_symbols_1d.csv"

# Bases that are money rather than projects. Edit this list if you disagree with it.
NOT_PROJECTS = {
    "USDT", "USDC", "BUSD", "FDUSD", "TUSD", "USDP", "USD1", "USDE", "DAI", "AEUR", "EURI",
    "EUR", "GBP", "AUD", "TRY", "BRL", "RUB", "ZAR", "NGN", "UAH", "IDR", "PLN", "RON",
    "ARS", "JPY", "MXN", "CZK", "COP",
}


def build_coins(rows):
    """Merge pairs into coins. Returns a list of dicts: base, first, last, quotes."""
    coins = {}
    for r in rows:
        c = coins.get(r["base"])
        if c is None:
            coins[r["base"]] = {"base": r["base"], "first": r["first_month"],
                                "last": r["last_month"], "quotes": {r["quote"]}}
        else:
            c["first"] = min(c["first"], r["first_month"])
            c["last"] = max(c["last"], r["last_month"])
            c["quotes"].add(r["quote"])
    return list(coins.values())


def coin_year_table(coins, ref_month):
    """One tuple per year: (year, coins with data, newly listed, ended that year, ended by now, % ended by now)."""
    first_year = min(int(c["first"][:4]) for c in coins)
    table = []
    for y in range(first_year, int(ref_month[:4]) + 1):
        with_data = [c for c in coins if int(c["first"][:4]) <= y <= int(c["last"][:4])]
        listed = sum(1 for c in with_data if int(c["first"][:4]) == y)
        ended_in_year = sum(1 for c in with_data if int(c["last"][:4]) == y and c["last"] < ref_month)
        ended_by_now = sum(1 for c in with_data if c["last"] < ref_month)
        pct = 100.0 * ended_by_now / len(with_data) if with_data else 0.0
        table.append((y, len(with_data), listed, ended_in_year, ended_by_now, pct))
    return table


def usdt_coverage_table(coins, ref_month):
    """
    By listing year: how many coins ever had a USDT pair, and how many never did.
    'Never USDT' coins vanish if the universe is restricted to USDT pairs.
    Returns tuples: (year, listed, with_usdt, never_usdt, never_usdt_ended).
    """
    first_year = min(int(c["first"][:4]) for c in coins)
    table = []
    for y in range(first_year, int(ref_month[:4]) + 1):
        cohort = [c for c in coins if int(c["first"][:4]) == y]
        if not cohort:
            continue
        never = [c for c in cohort if "USDT" not in c["quotes"]]
        never_ended = sum(1 for c in never if c["last"] < ref_month)
        table.append((y, len(cohort), len(cohort) - len(never), len(never), never_ended))
    return table


def main(path=CSV_PATH):
    rows = load_rows(path)
    with_months = [r for r in rows if r["n_months"] > 0]
    if not with_months:
        print("No pair has any daily data listed. Run fetch_symbols.py first.")
        return
    ref_month = max(r["last_month"] for r in with_months)

    flagged = leveraged_symbols(with_months)
    kept, n_lev, n_other, n_money = [], 0, 0, 0
    for r in with_months:
        if r["symbol"] in flagged:
            n_lev += 1
        elif r["quote"] == "OTHER":
            n_other += 1
        elif r["base"] in NOT_PROJECTS:
            n_money += 1
        else:
            kept.append(r)

    coins = build_coins(kept)
    if not coins:
        print("No coins left after exclusions.")
        return
    ended = sum(1 for c in coins if c["last"] < ref_month)

    print("## Step 0b-2 - coin-level audit (Binance public data archive, daily candles)")
    print(f"- Pairs with data: {len(with_months)}; left out: {n_lev} leveraged tokens, "
          f"{n_other} with unknown quote, {n_money} with a stablecoin/fiat base")
    print(f"- Pairs kept: {len(kept)}, merged into {len(coins)} coins")
    print(f"- Latest month in the archive (used as 'today'): {ref_month}")
    print(f"- A coin counts as 'ended' if ALL its pairs ended before {ref_month}")
    print(f"- Coins ended: {ended} of {len(coins)} ({100.0 * ended / len(coins):.1f}%)")

    print("\n### Coins by year")
    print("| Year | Coins with data | Newly listed | Ended that year | Of these, ended by now | % ended by now |")
    print("|---|---|---|---|---|---|")
    for y, n, listed, ended_in, ended_now, pct in coin_year_table(coins, ref_month):
        print(f"| {y} | {n} | {listed} | {ended_in} | {ended_now} | {pct:.1f}% |")

    print("\n### Coins that never had a USDT pair, by listing year")
    print("| Listing year | Coins listed | Ever had USDT pair | Never had USDT pair | Never-USDT that ended |")
    print("|---|---|---|---|---|")
    for y, listed, with_usdt, never, never_ended in usdt_coverage_table(coins, ref_month):
        print(f"| {y} | {listed} | {with_usdt} | {never} | {never_ended} |")

    print("\nReminders: coin = base ticker. Renames (a coin changing ticker) look like one coin ending and a")
    print("new one starting, and a reused ticker can merge two different assets. Step 0c checks prices.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else CSV_PATH)