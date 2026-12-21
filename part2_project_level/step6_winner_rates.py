"""
Step 6 - What share of projects reach big multiples at their peak? DESCRIPTIVE ONLY: no strategy, no traits yet.

Question: take every project (coin) on Binance's USDT list. Buy it at a fixed age after it started trading. Looking only at the
HIGHEST daily close in the next 365 days (what it did afterwards does not matter), what share of projects reached 1.5x, 2x, 3x, 5x,
10x, 20x? How fast? How much of the peak was still held a year later (this tells us how quickly an exit has to come)?

Reads data/prices/*.csv. No network. Writes data/step6_projects.csv (one row per project and entry age).
Nothing from 2025 on is used (momentum_backtest.load_universe refuses it).

Fixed BEFORE looking at any result
  Project      : the FIRST price segment of each USDT pair (the first stretch before any cut for a reused name or a 20-day gap).
                 Later pieces of a pair are not counted as projects: they are either a reused ticker or the same project after a halt.
                 Pairs whose first day is 2017-09-01 or earlier are left out: their real start is unknown (the archive begins 2017-08-17).
  Entry ages   : 7, 90 and 365 days after the first trading day. Entry price = that day's close (first available day within 5 days).
                 A project must still be trading on its entry day. A coin that stopped trading right after entry counts, with peak 1.0x.
  Window       : the 365 days after entry. Only entries whose full window ends by 2024-12-31 are used (so listings up to about 2023-12).
  Peak         : highest daily close in the window over the entry close. A project "reached X" if its peak is X or more.
                 Levels: 1.5x, 2x, 3x, 5x, 10x, 20x. No costs and no exit rule here: this is what the pumps looked like, not what could be sold.
  Liquid       : median traded value over the last 30 days up to entry (fewer if the coin is younger) of 1,000,000 USDT/day or more.
                 Shown next to ALL projects, because only the liquid ones could be bought in size.
  Cuts         : listing year (2017 to 2023). Pooled figures are dominated by 2020-2021; always read the by-year table.
  Variant count: 3 ages x 2 sets x 6 levels. Nothing is tuned and no result changes any later rule.
  Limits       : Binance chooses what to list (a project that never got listed is not here, so true base rates are lower);
                 the start of trading on Binance is not always the launch of the token; USDT pairs only; daily closes only;
                 listing years are not independent (market cycle); a few first segments end early at a cut (counted below).

Usage
  python step6_winner_rates.py
"""
import csv
import os
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date
from statistics import median

import momentum_backtest as mb

PRICE_DIR = mb.PRICE_DIR
OUT_PATH = os.path.join("data", "step6_projects.csv")
AGES = (7, 90, 365)
LEVELS = (1.5, 2.0, 3.0, 5.0, 10.0, 20.0)
WINDOW = 365
TOL = 5
LIQUID = 1_000_000
ARCHIVE_START = date(2017, 9, 1).toordinal()
END = mb.END


def projects(segs):
    """(first segments kept, symbols left out for an unknown start, symbols whose first segment is shorter than the pair's data)."""
    firsts = {s["symbol"]: s for sid, s in segs.items() if sid.endswith("#0")}
    kept = {sym: s for sym, s in firsts.items() if s["ords"][0] > ARCHIVE_START}
    return kept, len(firsts) - len(kept)


def measure(seg, age):
    """Row for one project at one entry age, or None if it is not measurable."""
    o, c, q = seg["ords"], seg["close"], seg["qv"]
    target = o[0] + age
    i = bisect_left(o, target)
    if i >= len(o) or o[i] - target > TOL:
        return None
    e = o[i] + WINDOW
    if e > END:
        return None
    j = bisect_right(o, e) - 1
    entry = c[i]
    base = {"symbol": seg["symbol"], "listed": date.fromordinal(o[0]), "age": age, "entry": date.fromordinal(o[i]),
            "entry_close": entry, "value": median(q[max(0, i - 29): i + 1])}
    base["liquid"] = base["value"] >= LIQUID
    base["dead"] = o[-1] < e
    if j > i:
        rel = [c[k] / entry for k in range(i + 1, j + 1)]
        base["peak"] = max(max(rel), 1.0)
        kpeak = i + 1 + rel.index(max(rel))
        base["days_peak"] = o[kpeak] - o[i] if max(rel) > 1.0 else 0
        base["end"] = rel[-1]
        for X in LEVELS:
            k = next((k for k in range(i + 1, j + 1) if c[k] / entry >= X), None)
            base[f"d{X:g}"] = None if k is None else o[k] - o[i]
    else:
        base.update({"peak": 1.0, "days_peak": 0, "end": 1.0})
        for X in LEVELS:
            base[f"d{X:g}"] = None
    return base


def collect(segs):
    kept, left_out = projects(segs)
    rows = []
    for sym in sorted(kept):
        for age in AGES:
            r = measure(kept[sym], age)
            if r:
                rows.append(r)
    return rows, len(kept), left_out


def share(rows, X):
    return sum(1 for r in rows if r["peak"] >= X) / len(rows) if rows else None


def pc(v, d=1):
    return "n/a" if v is None else f"{v * 100:.{d}f}%"


def fx(v, d=2):
    return "n/a" if v is None else f"{v:.{d}f}x"


def report(rows, n_projects, left_out, out_path=OUT_PATH):
    print(f"\n## Step 6 - Share of projects reaching big peaks within 365 days of entry ({n_projects} projects, {left_out} left out for an unknown start)")
    print("\n### Table 1 - Sample (projects measurable at each entry age)")
    print("| Entry age | Projects | of which liquid at entry | Listing years covered | Stopped trading inside the window |")
    print("|---|---|---|---|---|")
    for age in AGES:
        sub = [r for r in rows if r["age"] == age]
        yrs = sorted({r["listed"].year for r in sub})
        print(f"| {age} days | {len(sub)} | {sum(1 for r in sub if r['liquid'])} | {yrs[0] if yrs else 'n/a'} to {yrs[-1] if yrs else 'n/a'} | "
              f"{pc(sum(1 for r in sub if r['dead']) / len(sub)) if sub else 'n/a'} |")

    print("\n### Table 2 - Share of projects whose peak close in the next 365 days reached each level (listing years pooled)")
    print("| Entry age | Set | Projects | " + " | ".join(f"{X:g}x" for X in LEVELS) + " | Median peak |")
    print("|---|---|---|" + "---|" * len(LEVELS) + "---|")
    for age in AGES:
        for name, flt in (("All", lambda r: True), ("Liquid at entry", lambda r: r["liquid"])):
            sub = [r for r in rows if r["age"] == age and flt(r)]
            if not sub:
                print(f"| {age} days | {name} | 0 |" + " |" * (len(LEVELS) + 1))
                continue
            print(f"| {age} days | {name} | {len(sub)} | " + " | ".join(pc(share(sub, X)) for X in LEVELS) + f" | {fx(median(r['peak'] for r in sub))} |")

    years = sorted({r["listed"].year for r in rows})
    for age in AGES:
        print(f"\n### Table 3 ({age} days) - By listing year: share of all projects reaching each level (last column: 5x share among the liquid ones)")
        print("| Listing year | Projects | " + " | ".join(f"{X:g}x" for X in LEVELS) + " | Liquid projects | 5x among liquid |")
        print("|---|---|" + "---|" * len(LEVELS) + "---|---|")
        for y in years:
            sub = [r for r in rows if r["age"] == age and r["listed"].year == y]
            if not sub:
                continue
            liq = [r for r in sub if r["liquid"]]
            print(f"| {y} | {len(sub)} | " + " | ".join(pc(share(sub, X)) for X in LEVELS) + f" | {len(liq)} | {pc(share(liq, 5.0)) if liq else 'n/a'} |")

    print("\n### Table 4 - Anatomy of the winners (projects that reached 5x or more in the window)")
    print("| Entry age | Winners | Median days to first 5x | Median days to the peak | Median peak | Median share of the peak still held after 365 days | Ended below the entry price | Stopped trading |")
    print("|---|---|---|---|---|---|---|---|")
    for age in AGES:
        w = [r for r in rows if r["age"] == age and r["peak"] >= 5.0]
        if not w:
            print(f"| {age} days | 0 |" + " |" * 6)
            continue
        print(f"| {age} days | {len(w)} | {median(r['d5'] for r in w):.0f} | {median(r['days_peak'] for r in w):.0f} | {fx(median(r['peak'] for r in w))} | "
              f"{pc(median(r['end'] / r['peak'] for r in w), 0)} | {pc(sum(1 for r in w if r['end'] < 1) / len(w))} | {pc(sum(1 for r in w if r['dead']) / len(w))} |")

    print("\n### Table 5 - How the 5x-or-more winners are spread over listing years (share of all winners at that entry age)")
    print("| Entry age | " + " | ".join(str(y) for y in years) + " |")
    print("|---|" + "---|" * len(years))
    for age in AGES:
        w = [r for r in rows if r["age"] == age and r["peak"] >= 5.0]
        cnt = Counter(r["listed"].year for r in w)
        print(f"| {age} days | " + " | ".join(pc(cnt[y] / len(w), 0) if w else "n/a" for y in years) + " |")

    print("\n### Table 6 - The 15 biggest peaks at entry age 90 days (look for bad data or token swaps)")
    print("| Project | Started trading | Entry | Peak | Days to peak | Close after 365 days / entry | Stopped trading | Liquid at entry |")
    print("|---|---|---|---|---|---|---|---|")
    for r in sorted((r for r in rows if r["age"] == 90), key=lambda r: -r["peak"])[:15]:
        print(f"| {r['symbol']} | {r['listed']} | {r['entry']} | {fx(r['peak'])} | {r['days_peak']} | {fx(r['end'])} | {'yes' if r['dead'] else 'no'} | {'yes' if r['liquid'] else 'no'} |")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "started_trading", "entry_age_days", "entry_date", "entry_close", "median_30d_value", "liquid", "stopped_in_window",
                    "peak_multiple", "days_to_peak", "end_multiple"] + [f"days_to_{X:g}x" for X in LEVELS])
        for r in sorted(rows, key=lambda r: (r["age"], r["listed"], r["symbol"])):
            w.writerow([r["symbol"], r["listed"].isoformat(), r["age"], r["entry"].isoformat(), f"{r['entry_close']:.8g}", f"{r['value']:.0f}",
                        int(r["liquid"]), int(r["dead"]), f"{r['peak']:.4f}", r["days_peak"], f"{r['end']:.4f}"] +
                       ["" if r[f"d{X:g}"] is None else r[f"d{X:g}"] for X in LEVELS])
    print(f"\nEvery project and entry age is saved in {out_path}.")


def main(price_dir=PRICE_DIR, out_path=OUT_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    rows, n, left_out = collect(segs)
    report(rows, n, left_out, out_path)


if __name__ == "__main__":
    main()
