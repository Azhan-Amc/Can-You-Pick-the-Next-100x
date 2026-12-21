"""
Step 12 - Independent check of the base rates (Tables 3 and 4 of the paper) and the concentration figures.

Written separately from base_rates.py, with pandas, straight from the raw price files. It re-implements the
same definitions (snapshot on the 1st of each month 2020-01 to 2023-12, 365-day window, series cut at a one-day
jump of 5x or a gap over 20 days, liquidity = median USDT per day over the last 30 days) and prints the numbers
to compare. Written by the same author with AI assistance: an internal cross-check, not a third-party replication.

Usage (from part1_universe_and_rules, after fetch_prices.py)
  python ../part3_locked_test_and_screen/step12_independent_check.py
"""
import glob
import os

import numpy as np
import pandas as pd

SNAPS = pd.date_range("2020-01-01", "2023-12-01", freq="MS")
rows = []
for p in glob.glob(os.path.join("data", "prices", "*.csv")):
    sym = os.path.basename(p)[:-4]
    d = pd.read_csv(p, parse_dates=["date"]).set_index("date")
    c = d["close"]
    gap = c.index.to_series().diff().dt.days
    seg = ((gap > 20) | (c / c.shift(1) >= 5)).cumsum()
    for _, g in d.groupby(seg.values):
        gc, gv = g["close"], g["quote_volume"]
        for s in SNAPS:
            if s not in gc.index:
                continue
            e = s + pd.Timedelta(days=365)
            w = gc[(gc.index > s) & (gc.index <= e)]
            entry = gc[s]
            i = gc.index.get_loc(s)
            rows.append((s, sym, w.iloc[-1] / entry if len(w) else 1.0, w.max() / entry if len(w) else 1.0,
                         gc.index[-1] < e, gv.iloc[max(0, i - 29): i + 1].median()))
df = pd.DataFrame(rows, columns=["s", "sym", "end", "mx", "dead", "vol"])
df["beat"] = df.end > df.s.map(df[df.sym == "BTCUSDT"].set_index("s")["end"])

print("| Min USDT/day | Coin-months | Coins | Stopped | Lost 80%+ | Ended 5x+ | Ended 10x+ | Touched 5x+ | Median | Beat BTC | Below 1x | Share explaining all net gain |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for lv in (0, 100_000, 1_000_000):
    x = df[df.vol >= lv]
    g = np.sort(x.end.values - 1)[::-1]
    share = (np.argmax(np.cumsum(g) >= g.sum()) + 1) / len(g)
    print(f"| {lv:,} | {len(x)} | {x.sym.nunique()} | {x.dead.mean():.1%} | {(x.end <= 0.2).mean():.1%} | "
          f"{(x.end >= 5).mean():.1%} | {(x.end >= 10).mean():.1%} | {(x.mx >= 5).mean():.1%} | {x.end.median():.2f}x | "
          f"{x.beat.mean():.1%} | {(x.end < 1).mean():.1%} | {share:.1%} |")
print("\n| Year bought | Coin-months | Lost 80%+ | Ended 5x+ | Touched 5x+ | Median | Beat BTC |")
print("|---|---|---|---|---|---|---|")
for y in range(2020, 2024):
    x = df[df.s.dt.year == y]
    print(f"| {y} | {len(x)} | {(x.end <= 0.2).mean():.1%} | {(x.end >= 5).mean():.1%} | {(x.mx >= 5).mean():.1%} | "
          f"{x.end.median():.2f}x | {x.beat.mean():.1%} |")
