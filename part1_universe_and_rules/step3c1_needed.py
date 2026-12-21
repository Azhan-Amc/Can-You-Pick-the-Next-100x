"""
Step 3c-1, part 1 - which hourly candles do we need? Lists the days when a resting limit sell would first have been hit.
No returns are computed here; this only counts and lists days, so nothing in it can be tuned toward a result.

THE 3c-1 DESIGN (fixed here, before any hourly data or result exists; step3c1_limit_sell.py must follow it exactly)
  Base       : Step 4c unchanged: same universe, 48 monthly cohorts (2020-01 to 2023-12), 12 sleeves, buy at the open of the 1st,
               12-month horizon, costs 0.8% / 1.6% / 2.4% round trip, dead coins sold at last close less 30% (0% and 100% shown).
  Exit       : a resting limit sell at T x the entry price, placed at entry. T = 2, 3, 5, 10. (2x is new; 4c had 3x, 5x, 10x.)
  Reached    : the limit counts as reached only if the price traded THROUGH it: daily high >= 1.01 x T x entry. A touch at exactly
               the limit usually does not fill a resting order.
  One attempt: the FIRST day the daily high reaches the trigger is the only fill attempt. Hourly candles of that day decide it:
               add up the traded value (USDT) of every hour whose high >= the trigger. Filled, at the limit price T x entry, if that
               sum is at least 20 x N, where N is the assumed size of one position: N = 100 USDT (main), 1,000 USDT (sensitivity).
               In words: our order must be at most 5% of what traded at or above our price. If filled, proceeds are cash from that day.
  Not filled : the order is cancelled and the Step 4c rule takes over from that day on: first daily close >= T x entry, sold at the
               next open. Otherwise the position runs to the 12-month expiry as usual.
  Also shown : the same close rule alone (Step 4c) for the same T, the 12-month hold, BTC on the same sleeves, calendar years,
               dead coins at 0% / 30% / 100% loss, no memes, 20 random coins per cohort (100 runs, seed 12345), fill rate by year.
  Pass test  : a rung T counts only if all six are yes:
                 1. final account at 1.6% is higher than the same T with the close rule alone (full period and 2020-12 to 2023-12);
                 2. window return above the 12-month hold's AND a smaller worst drop than the hold's;
                 3. final account above 1.0x at 2.4%;
                 4. still higher than the close rule alone with N = 1,000 USDT;
                 5. at least 60% of first attempts filled (N = 100);
                 6. 20-coin median above 1.0x and above the hold's 20-coin median.
  Variant count: 4 rungs x 3 costs, plus N = 1,000, plus the Step 4c extra checks. Nothing else.
  Limits     : hourly traded value inside the hour is not all at the high, so the fill test is a rule of thumb, not a fill record.
               One attempt per position, Binance-listed coins only, no halal screen, about four independent regimes.
               The Step 4c limits all remain. A paper on Telegram pump groups (Fantazzini and Xiao 2023, Econometrics) is context only:
               we never try to predict or join a pump; we only ask whether a standing sell order would have been filled.

This script writes data/step3c1_needed.csv (symbol, date, month): the first-attempt days, to be fetched as hourly files.

Usage
  python step3c1_needed.py
"""
import csv
import os
from collections import Counter
from datetime import date

import momentum_backtest as mb
import step3c_census as c3
import step4c_target_exit as sc

PRICE_DIR = mb.PRICE_DIR
NEEDED_PATH = os.path.join("data", "step3c1_needed.csv")
RUNGS = (2.0, 3.0, 5.0, 10.0)
THROUGH = 1.01


def first_attempts(segs, price_dir):
    """[(symbol, ordinal of the first day the high traded through the limit, rung, cohort ordinal)] for every position and rung."""
    raw, out = {}, []
    for y in range(2020, 2024):
        for m in range(1, 13):
            d, E = date(y, m, 1).toordinal(), date(y + 1, m, 1).toordinal()
            for sid in sc.eligible(segs, d):
                s = segs[sid]
                sym = s["symbol"]
                if sym not in raw:
                    raw[sym] = c3.load_highs(price_dir, sym)
                o, hi = s["ords"], raw[sym]
                k0 = s["idx"][d]
                entry = s["open"][k0]
                for T in RUNGS:
                    trigger = THROUGH * T * entry
                    k = k0
                    while k < len(o) and o[k] < E:
                        if hi[o[k]][1] >= trigger:
                            out.append((sym, o[k], T, d))
                            break
                        k += 1
    return out


def report(segs, price_dir=PRICE_DIR, path=NEEDED_PATH):
    att = first_attempts(segs, price_dir)
    pos = sum(len(sc.eligible(segs, date(y, m, 1).toordinal())) for y in range(2020, 2024) for m in range(1, 13))
    days = sorted({(s, d) for s, d, _, _ in att})
    months = sorted({(s, date.fromordinal(d).strftime("%Y-%m")) for s, d in days})
    print(f"\n## Step 3c-1 part 1 - first fill attempts of a resting limit sell (high traded 1% through the limit), {pos:,} positions")
    print("\n| Rung | Positions where the limit was reached | Share of positions | Distinct coin-days | ")
    print("|---|---|---|---|")
    for T in RUNGS:
        a = [x for x in att if x[2] == T]
        print(f"| {T:g}x | {len(a):,} | {len(a) / pos * 100:.1f}% | {len({(s, d) for s, d, _, _ in a}):,} |")
    by_year = Counter(date.fromordinal(d).year for _, d in days)
    print(f"\nAll rungs together: {len(days):,} distinct coin-days to check, in {len(months):,} coin-months. "
          f"By year: " + ", ".join(f"{y}: {by_year[y]}" for y in sorted(by_year)) + ".")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "date", "month"])
        for s, d in days:
            w.writerow([s, date.fromordinal(d).isoformat(), date.fromordinal(d).strftime("%Y-%m")])
    print(f"Saved in {path}.")
    return att, days, months


def main(price_dir=PRICE_DIR):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    report(mb.load_universe(price_dir), price_dir)


if __name__ == "__main__":
    main()
