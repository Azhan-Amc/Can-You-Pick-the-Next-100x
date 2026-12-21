"""
Step 3c-0 - Census of intraday spikes in the daily data we already have. Descriptive only: no strategy, no hourly data yet.

Question: among liquid coins, how often did the daily HIGH reach 1.5x / 2x / 3x the PREVIOUS DAY'S CLOSE, and did the spike hold
or fade? This decides whether it is worth downloading hourly candles for a real test (Step 3c-1). A resting sell order placed at
the prior close times X would have been touched on exactly these days.

Reads data/prices/*.csv. No network. Nothing from 2025 on is loaded (momentum_backtest.load_universe refuses it).

Fixed BEFORE looking at any result
  Universe   : same as Steps 3-4d. On day d a coin is counted if it has traded 60+ days and its median traded value over the
               30 days ending d-1 is 1,000,000 USDT/day or more. Segments are cut as in earlier steps (5x close-to-close jump
               or a gap of over 20 days).  Days 2020-01-01 to 2024-12-31. Only days that follow a day with data.
  Event      : day d with  high(d) / close(d-1) >= X,  X in 1.5, 2, 3.
  Per event  : close/previous close, close/high (how much of the spike was given back by the close), the largest close in the
               next 7 days relative to the high (did it keep going?), day's traded value over the 30-day median, meme flag.
  Bad data   : rows where the high is below the open or the close are counted and reported, and such rows are never events.
               Every event with high/previous close >= 5 is listed by hand in Table 3 so a bad tick can be spotted.
  Gate       : Step 3c-1 (hourly candles, realistic fills) is worth doing only if ALL are true at X = 2:
                 1. at least 100 events;
                 2. at least 30 different coins;
                 3. the 10 most frequent coins make up at most 40% of the events;
                 4. no single calendar year holds more than 60% of the events;
                 5. median traded value on event days at least 2x the 30-day median (a spike on no volume is a thin print);
                 6. at least 60 events remain when memes are removed.
               If the gate fails, 3c stops here: spikes are too rare or too concentrated to build a method on.
  Variant count: 3 thresholds, nothing else. Memes are a declared split (list fixed in momentum_backtest.py), not a filter.
  Limit      : a daily high says the price traded there, not how much could be sold there. Volume at the spike needs hourly data.

Usage
  python step3c_census.py
"""
import csv
import os
from collections import Counter
from datetime import date
from statistics import median

import momentum_backtest as mb

PRICE_DIR = mb.PRICE_DIR
EVENTS_PATH = os.path.join("data", "step3c_events.csv")
START, END = mb.START, mb.END
THRESHOLDS = (1.5, 2.0, 3.0)
LIST_FROM = 5.0
FWD = 7
GATE = dict(events=100, coins=30, top10=0.40, year=0.60, volratio=2.0, nomeme=60)


def load_highs(price_dir, symbol):
    """{ordinal: (open, high, close)} for one symbol, raw rows."""
    out = {}
    with open(os.path.join(price_dir, symbol + ".csv"), newline="") as f:
        for r in csv.DictReader(f):
            o = date.fromisoformat(r["date"]).toordinal()
            if o <= END:
                out[o] = (float(r["open"]), float(r["high"]), float(r["close"]))
    return out


def scan(segs, price_dir):
    """Returns (events, coin_days_by_year, bad_rows). One pass over every segment."""
    raw, events, days, bad = {}, [], Counter(), 0
    for sid, s in segs.items():
        sym = s["symbol"]
        if sym not in raw:
            raw[sym] = load_highs(price_dir, sym)
        r = raw[sym]
        o, c, qv, v30 = s["ords"], s["close"], s["qv"], s["vol30"]
        for k in range(1, len(o)):
            d = o[k]
            if d < START or d > END or d - 1 != o[k - 1]:
                continue
            if d - 1 - o[0] < mb.MIN_AGE or v30[k - 1] < mb.MIN_VOL:
                continue
            op, hi, cl = r[d]
            if hi < max(op, cl) * (1 - 1e-9):
                bad += 1
                continue
            year = date.fromordinal(d).year
            days[year] += 1
            ref = c[k - 1]
            h = hi / ref
            if h < min(THRESHOLDS):
                continue
            nxt = [c[j] for j in range(k + 1, min(k + 1 + FWD, len(o))) if o[j] - d <= FWD]
            events.append({"sid": sid, "symbol": sym, "ord": d, "year": year, "ref": ref, "high": hi, "close": cl,
                           "h": h, "c": cl / ref, "fade": cl / hi, "next_max": (max(nxt) / hi) if nxt else None,
                           "volratio": qv[k] / v30[k - 1] if v30[k - 1] > 0 else None,
                           "meme": sym[:-4] in mb.MEME_BASES})
    return events, days, bad


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def med(xs):
    xs = [x for x in xs if x is not None]
    return median(xs) if xs else None


def fmt(x, d=2, suffix="x"):
    return "n/a" if x is None else f"{x:.{d}f}{suffix}"


def gate(events, X):
    ev = [e for e in events if e["h"] >= X]
    if not ev:
        return [False] * 6, {}
    coins = Counter(e["symbol"] for e in ev)
    years = Counter(e["year"] for e in ev)
    top10 = sum(n for _, n in coins.most_common(10)) / len(ev)
    ymax = max(years.values()) / len(ev)
    vr = med([e["volratio"] for e in ev])
    nm = sum(1 for e in ev if not e["meme"])
    facts = {"events": len(ev), "coins": len(coins), "top10": top10, "ymax": ymax, "vr": vr, "nomeme": nm}
    ok = [len(ev) >= GATE["events"], len(coins) >= GATE["coins"], top10 <= GATE["top10"], ymax <= GATE["year"],
          vr is not None and vr >= GATE["volratio"], nm >= GATE["nomeme"]]
    return ok, facts


def report(segs, price_dir=PRICE_DIR, events_path=EVENTS_PATH):
    events, days, bad = scan(segs, price_dir)
    years = sorted(days)
    print("\n## Step 3c-0 - census of intraday spikes (daily high against the previous close), liquid coins, 2020-2024")
    print(f"\nEligible coin-days: {sum(days.values()):,}. Rows with a high below the open or close (ignored): {bad}.")
    print("\n### Table 1 - events by year")
    print("| Year | Eligible coin-days | " + " | ".join(f"High >= {X}x (events / per 1,000 coin-days)" for X in THRESHOLDS) + " |")
    print("|---|---|" + "---|" * len(THRESHOLDS))
    for y in years:
        cells = []
        for X in THRESHOLDS:
            n = sum(1 for e in events if e["year"] == y and e["h"] >= X)
            cells.append(f"{n} / {n / days[y] * 1000:.1f}")
        print(f"| {y} | {days[y]:,} | " + " | ".join(cells) + " |")

    print("\n### Table 2 - what the spikes look like")
    print("| Threshold | Events | Coins | Top-10 coins' share | Biggest year's share | Memes' share | Median day value / 30-day median "
          "| Median close / previous close | Median close / high | Closed below previous close | Closed at or above the threshold "
          "| Next 7 days' best close at or above the high |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for X in THRESHOLDS:
        ev = [e for e in events if e["h"] >= X]
        if not ev:
            print(f"| {X}x | 0 |" + " |" * 10)
            continue
        ok, f = gate(events, X)
        nx = [e for e in ev if e["next_max"] is not None]
        print(f"| {X}x | {f['events']} | {f['coins']} | {pct(f['top10'])} | {pct(f['ymax'])} | "
              f"{pct(sum(1 for e in ev if e['meme']) / len(ev))} | {fmt(f['vr'], 1)} | {fmt(med([e['c'] for e in ev]))} | "
              f"{fmt(med([e['fade'] for e in ev]))} | {pct(sum(1 for e in ev if e['c'] < 1) / len(ev))} | "
              f"{pct(sum(1 for e in ev if e['c'] >= X) / len(ev))} | "
              f"{pct(sum(1 for e in nx if e['next_max'] >= 1) / len(nx)) if nx else 'n/a'} |")

    big = sorted((e for e in events if e["h"] >= LIST_FROM), key=lambda e: -e["h"])
    print(f"\n### Table 3 - every event with high >= {LIST_FROM:g}x the previous close (look for bad ticks)")
    print("| Coin | Date | High / previous close | Close / previous close | Day value / 30-day median |")
    print("|---|---|---|---|---|")
    for e in big:
        print(f"| {e['symbol']} | {date.fromordinal(e['ord'])} | {e['h']:.2f}x | {e['c']:.2f}x | {fmt(e['volratio'], 1)} |")
    if not big:
        print("| (none) | | | | |")

    ok, f = gate(events, 2.0)
    names = ["1. at least 100 events", "2. at least 30 coins", "3. top-10 coins at most 40% of events",
             "4. no year above 60% of events", "5. median day value at least 2x normal", "6. at least 60 events without memes"]
    print("\n### Table 4 - gate written before the run (all six must be yes, at 2x)")
    print("| Condition | Value | Result |")
    print("|---|---|---|")
    vals = ["n/a"] * 6 if not f else [str(f["events"]), str(f["coins"]), pct(f["top10"]), pct(f["ymax"]), fmt(f["vr"], 1), str(f["nomeme"])]
    for n_, v_, k_ in zip(names, vals, ok):
        print(f"| {n_} | {v_} | {'yes' if k_ else 'no'} |")
    allok = all(ok)
    print(f"\nGate: {'PASS - hourly candles are worth downloading for Step 3c-1' if allok else 'FAIL - Step 3c stops here'}")

    os.makedirs(os.path.dirname(events_path) or ".", exist_ok=True)
    with open(events_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["symbol", "date", "prev_close", "high", "close", "high_over_prev", "close_over_prev", "close_over_high",
                    "next7_best_close_over_high", "day_value_over_median", "meme"])
        for e in sorted(events, key=lambda e: (e["ord"], e["symbol"])):
            w.writerow([e["symbol"], date.fromordinal(e["ord"]).isoformat(), e["ref"], e["high"], e["close"],
                        f"{e['h']:.4f}", f"{e['c']:.4f}", f"{e['fade']:.4f}",
                        "" if e["next_max"] is None else f"{e['next_max']:.4f}",
                        "" if e["volratio"] is None else f"{e['volratio']:.3f}", int(e["meme"])])
    print(f"\nAll events (high >= {min(THRESHOLDS)}x) are saved in {events_path}.")
    return allok


def main(price_dir=PRICE_DIR):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    report(segs, price_dir)


if __name__ == "__main__":
    main()
