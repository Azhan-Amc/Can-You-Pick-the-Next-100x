"""
Step 3 audit - READ ONLY. Changes nothing, tests no new idea.

Question: are the Step 3 losses (especially 2022 and 2024) real, or is there a bug?
It re-checks the trades in data/step3_trades.csv straight from the raw price files, with simple separate code.

Prints:
  A. trades per entry year (count, winners, median, average)
  B. average and highest number of positions open per year
  C. the 15 worst trades
  D. 12 trades picked at random: price multiple and breakout signal re-computed from the raw files
  E. trades that lost 80%+ (possible token swaps or bad data)
  F. anatomy of the worst drawdown: dates, how much was the market, how much was fees, how much was
     buying after the breakout and selling after the breakdown (the gap between the signal price and the fill price)

Usage
  python audit_step3.py
"""
import csv
import os
import random
from datetime import date, timedelta

import momentum_backtest as mb

PRICE_DIR = os.path.join("data", "prices")
TRADES = os.path.join("data", "step3_trades.csv")
SIDE = 0.008   # the trades file was written at 1.6% round trip = 0.8% per side
N_IN = 55


def load_prices(symbol, cache={}):
    if symbol not in cache:
        rows = {}
        with open(os.path.join(PRICE_DIR, symbol + ".csv"), newline="") as f:
            for r in csv.DictReader(f):
                rows[date.fromisoformat(r["date"])] = (float(r["open"]), float(r["close"]))
        cache[symbol] = rows
    return cache[symbol]


def load_trades():
    out = []
    with open(TRADES, newline="") as f:
        for r in csv.DictReader(f):
            out.append({"symbol": r["symbol"], "entry": date.fromisoformat(r["entry_date"]),
                        "exit": date.fromisoformat(r["exit_date"]), "kind": r["exit_kind"],
                        "mult": float(r["net_multiple_at_1.6pct"])})
    return out


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def main():
    if not os.path.exists(TRADES):
        print(f"{TRADES} not found. Run momentum_backtest.py first.")
        return
    trades = load_trades()
    print(f"\n## Step 3 audit ({len(trades)} trades)")

    print("\n### A - trades by entry year (net of 1.6% round trip)")
    print("| Year | Trades | Winners | Median | Average | Sold at delisting or end |")
    print("|---|---|---|---|---|---|")
    for y in range(2020, 2025):
        t = [x for x in trades if x["entry"].year == y]
        if not t:
            continue
        m = [x["mult"] for x in t]
        print(f"| {y} | {len(t)} | {sum(1 for v in m if v > 1) / len(t) * 100:.1f}% | {median(m):.2f}x | "
              f"{sum(m) / len(m):.2f}x | {sum(1 for x in t if x['kind'] == 'close')} |")

    print("\n### B - positions open at the same time")
    print("| Year | Average | Highest |")
    print("|---|---|---|")
    d, end = date(2020, 1, 1), date(2024, 12, 31)
    counts = {}
    while d <= end:
        counts[d] = sum(1 for x in trades if x["entry"] <= d <= x["exit"])
        d += timedelta(days=1)
    for y in range(2020, 2025):
        c = [v for k, v in counts.items() if k.year == y]
        print(f"| {y} | {sum(c) / len(c):.1f} | {max(c)} |")

    print("\n### C - the 15 worst trades")
    print("| Coin | In | Out | How it ended | Net multiple |")
    print("|---|---|---|---|---|")
    for x in sorted(trades, key=lambda t: t["mult"])[:15]:
        print(f"| {x['symbol']} | {x['entry']} | {x['exit']} | {'sold at open' if x['kind'] == 'open' else 'sold at close (delisted/end)'} | {x['mult']:.3f}x |")

    print("\n### D - 12 random trades re-checked from the raw price files")
    print("| Coin | In | Multiple in file | Multiple re-computed | Match | Day before entry closed above the 55 previous closes |")
    print("|---|---|---|---|---|---|")
    bad = 0
    for x in random.Random(1).sample(trades, min(12, len(trades))):
        p = load_prices(x["symbol"])
        entry = p[x["entry"]][0]
        ex = p[x["exit"]][0] if x["kind"] == "open" else p[x["exit"]][1]
        mine = ex / entry * (1 - SIDE) ** 2
        sig_day = x["entry"] - timedelta(days=1)
        prev = [p[sig_day - timedelta(days=k)][1] for k in range(1, N_IN + 1) if sig_day - timedelta(days=k) in p]
        sig = sig_day in p and len(prev) >= 40 and p[sig_day][1] > max(prev)
        ok = abs(mine - x["mult"]) < 0.001
        bad += (not ok) + (not sig)
        print(f"| {x['symbol']} | {x['entry']} | {x['mult']:.3f}x | {mine:.3f}x | {'yes' if ok else 'NO'} | {'yes' if sig else 'NO'} |")
    print(f"Mismatches found: {bad}")

    print("\n### E - trades that lost 80% or more")
    lost = [x for x in trades if x["mult"] <= 0.2]
    print(f"{len(lost)} trades.")
    for x in sorted(lost, key=lambda t: t["mult"])[:15]:
        print(f"- {x['symbol']} {x['entry']} to {x['exit']}: {x['mult']:.3f}x")
    drawdown_anatomy()


def drawdown_anatomy(price_dir=None):
    segs = mb.load_universe(price_dir or PRICE_DIR)
    trades = mb.make_trades(segs, *mb.PRIMARY)
    eq = mb.run_equity(trades, segs, 0.008)
    eq0 = mb.run_equity(trades, segs, 0.0)
    btc = mb.run_equity([("BTCUSDT#0", mb.START, mb.END, "close")], segs, 0.008, slots=1)
    bsk = mb.basket_equity(segs, 0.008)
    peak_i, peak, worst, w_peak, w_trough = 0, eq[0], 0.0, 0, 0
    for i, v in enumerate(eq):
        if v > peak:
            peak, peak_i = v, i
        dd = v / peak - 1
        if dd < worst:
            worst, w_peak, w_trough = dd, peak_i, i
    day = lambda i: date.fromordinal(mb.START + i)
    print("\n### F - anatomy of the worst drawdown (main rule, 1.6% round trip)")
    print(f"- Peak {day(w_peak)} at {eq[w_peak]:.2f}x, trough {day(w_trough)} at {eq[w_trough]:.2f}x: {worst * 100:.1f}% over {w_trough - w_peak} days")
    ret = lambda e: e[w_trough] / e[w_peak] - 1
    print("| Same window | Return |")
    print("|---|---|")
    print(f"| Strategy with fees | {ret(eq) * 100:.1f}% |")
    print(f"| Strategy with no fees at all | {ret(eq0) * 100:.1f}% |")
    print(f"| BTC buy and hold | {ret(btc) * 100:.1f}% |")
    print(f"| Equal-weight basket | {ret(bsk) * 100:.1f}% |")
    lo, hi = mb.START + w_peak, mb.START + w_trough
    inwin = [t for t in trades if t[1] <= hi and t[2] >= lo]
    entered = [t for t in trades if lo <= t[1] <= hi]
    mults = [mb.trade_multiple(t, segs, 0.008) for t in entered]
    avg_pos = sum(min(t[2], hi) - max(t[1], lo) + 1 for t in inwin) / (hi - lo + 1)
    print(f"- Trades open at some point in the window: {len(inwin)}. Average positions: {avg_pos:.1f} of 10.")
    if mults:
        print(f"- Trades entered in the window: {len(entered)}, winners {sum(1 for m in mults if m > 1) / len(mults) * 100:.1f}%, median {median(mults):.2f}x")

    def gaps(ts):
        eg, xg = [], []
        for sid, e, x, kind in ts:
            s = segs[sid]
            ie = s["idx"][e]
            eg.append(s["open"][ie] / s["close"][ie - 1] - 1)
            if kind == "open":
                ix = s["idx"][x]
                xg.append(s["open"][ix] / s["close"][ix - 1] - 1)
        return eg, xg

    for label, ts in (("all trades", trades), ("trades in the window", entered)):
        eg, xg = gaps(ts)
        if eg:
            print(f"- {label}: buying at the next open instead of the signal close cost on average {sum(eg) / len(eg) * 100:.1f}% "
                  f"(median {median(eg) * 100:.1f}%); selling at the next open instead of the signal close: "
                  f"{(sum(xg) / len(xg) * 100) if xg else 0:.1f}% on average (median {(median(xg) * 100) if xg else 0:.1f}%)")
    print("- Worst trades entered in the window:")
    for t in sorted(entered, key=lambda t: mb.trade_multiple(t, segs, 0.008))[:5]:
        print(f"  {segs[t[0]]['symbol']} {date.fromordinal(t[1])} to {date.fromordinal(t[2])}: {mb.trade_multiple(t, segs, 0.008):.3f}x")


if __name__ == "__main__":
    main()
