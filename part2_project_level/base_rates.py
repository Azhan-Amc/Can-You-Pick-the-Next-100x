"""
Step 2b - Base rates. Descriptive only: NO strategy is tested here.

Question: if you had bought a coin at the start of a month, what happened over the next 12 months?
How often did it lose 80% or more, and how often did it end up 5x or 10x higher?

Reads data/prices/*.csv (made by fetch_prices.py). No network needed.
Writes data/base_rates_obs.csv (one row per coin per monthly snapshot, reused by Step 3)
and prints tables to paste into results_log.md.

Definitions, fixed BEFORE looking at any result
  Snapshots   : the 1st of every month from 2020-01 to 2023-12 (48 dates). Each one looks 365 days ahead,
                so every window ends by 2024-11-30. Nothing from 2025 on is used.
  Universe    : every coin with a price on the snapshot date, no matter how new, dead later, or illiquid.
  Entry       : that day's close. Nothing after the snapshot date is used to decide who is in the universe.
  end multiple: close 365 days later divided by entry.
  touched     : the highest daily CLOSE in the window divided by entry (closes, not intraday highs).
  Delisted    : the coin stopped trading before the window ended. Its end multiple uses its last close.
                "fail incl. delisted" is the pessimistic version: delisted counts as a failure, whatever its last price.
  Liquidity   : median USDT traded per day over the 30 days up to the snapshot (fewer if the coin is newer).
                Three fixed levels are shown side by side: none, 100,000 and 1,000,000 USDT.
  Age buckets : under 180 days, 180 days to 2 years, over 2 years since the coin's first day of data.
  Reused names: a one-day jump of 5x or more (e.g. a dead token's ticker reused by a new token), or a data gap
                longer than 20 days, cuts the series: the earlier piece counts as a coin that ended,
                the later piece as a new coin. Table 4 shows the effect of this rule.
  Variant count so far: 3 liquidity levels x 3 age buckets x 4 start years, plus raw vs split. All descriptive.

Usage
  python base_rates.py
"""
import csv
import glob
import os
from bisect import bisect_left, bisect_right
from datetime import date
from statistics import median

PRICE_DIR = os.path.join("data", "prices")
OBS_PATH = os.path.join("data", "base_rates_obs.csv")

HORIZON_DAYS = 365
SNAP_FIRST = date(2020, 1, 1)
SNAP_LAST = date(2023, 12, 1)
JUMP_RATIO = 5.0
MAX_GAP_DAYS = 20
LOSS_LEVEL = 0.2            # end multiple at or below this = lost 80% or more
UP_LEVELS = (5.0, 10.0)
LIQUIDITY_LEVELS = (0, 100_000, 1_000_000)
AGE_BUCKETS = (("under 180 days", 0, 180), ("180 days to 2 years", 180, 730), ("over 2 years", 730, None))
OBS_FIELDS = ["snapshot", "symbol", "segment", "age_days", "vol30", "entry", "end_mult", "max_mult", "min_mult", "delisted"]


def load_series(path):
    ords, close, qv = [], [], []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            ords.append(date.fromisoformat(row["date"]).toordinal())
            close.append(float(row["close"]))
            qv.append(float(row["quote_volume"]))
    for a, b in zip(ords, ords[1:]):
        if b <= a:
            raise ValueError(f"dates are not increasing in {path}")
    return ords, close, qv


def make_segments(symbol, ords, close, qv, split):
    """Cut a pair's series at reused-name jumps and long gaps. Returns (segments, breaks)."""
    if not split:
        return [{"symbol": symbol, "id": f"{symbol}#0", "ords": ords, "close": close, "qv": qv}], []
    cuts, breaks = [0], []
    for i in range(1, len(ords)):
        gap = ords[i] - ords[i - 1]
        if gap > MAX_GAP_DAYS:
            kind = "gap"
        elif close[i] >= JUMP_RATIO * close[i - 1]:
            kind = "jump"
        else:
            continue
        cuts.append(i)
        breaks.append({"symbol": symbol, "kind": kind, "date": date.fromordinal(ords[i]),
                       "prev": close[i - 1], "new": close[i], "ratio": close[i] / close[i - 1],
                       "gap_days": gap, "vol_prev": qv[i - 1], "vol_new": qv[i]})
    cuts.append(len(ords))
    segments = []
    for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        segments.append({"symbol": symbol, "id": f"{symbol}#{k}",
                         "ords": ords[a:b], "close": close[a:b], "qv": qv[a:b]})
    return segments, breaks


def snapshot_ordinals():
    out, y, m = [], SNAP_FIRST.year, SNAP_FIRST.month
    while date(y, m, 1) <= SNAP_LAST:
        out.append(date(y, m, 1).toordinal())
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def window_stats(ords, close, i, s):
    """Outcome from index i (snapshot day s). Returns (end, max, min, delisted) as multiples of entry."""
    e = s + HORIZON_DAYS
    j = bisect_right(ords, e) - 1
    entry = close[i]
    if j > i:
        window = close[i + 1: j + 1]
        end, mx, mn = close[j] / entry, max(window) / entry, min(window) / entry
    else:
        end = mx = mn = 1.0
    return end, mx, mn, ords[-1] < e


def btc_multiples(ords, close, snapshots):
    out = {}
    for s in snapshots:
        i = bisect_left(ords, s)
        if i >= len(ords) or ords[i] != s:
            raise ValueError(f"BTCUSDT has no price on {date.fromordinal(s)}")
        out[s] = window_stats(ords, close, i, s)[0]
    return out


def segment_observations(seg, snapshots, btc_mult):
    out = []
    ords, close, qv = seg["ords"], seg["close"], seg["qv"]
    for s in snapshots:
        i = bisect_left(ords, s)
        if i >= len(ords) or ords[i] != s:
            continue  # not trading on that day: not in the universe
        end, mx, mn, delisted = window_stats(ords, close, i, s)
        out.append({"snap": s, "symbol": seg["symbol"], "segment": seg["id"], "age": s - ords[0],
                    "vol30": median(qv[max(0, i - 29): i + 1]), "entry": close[i],
                    "end": end, "max": mx, "min": mn, "delisted": delisted,
                    "beat_btc": end > btc_mult[s]})
    return out


def metrics(obs):
    n = len(obs)
    if n == 0:
        return None
    ends = sorted(o["end"] for o in obs)
    share = lambda pred: sum(1 for o in obs if pred(o)) / n
    return {
        "n": n,
        "coins": len({o["symbol"] for o in obs}),
        "delisted": share(lambda o: o["delisted"]),
        "lost80": share(lambda o: o["end"] <= LOSS_LEVEL),
        "fail": share(lambda o: o["end"] <= LOSS_LEVEL or o["delisted"]),
        "end5": share(lambda o: o["end"] >= UP_LEVELS[0]),
        "end10": share(lambda o: o["end"] >= UP_LEVELS[1]),
        "max5": share(lambda o: o["max"] >= UP_LEVELS[0]),
        "max10": share(lambda o: o["max"] >= UP_LEVELS[1]),
        "median": median(ends),
        "mean": sum(ends) / n,
        "beat": share(lambda o: o["beat_btc"]),
    }


def round_trips(obs):
    """Among coins that touched 5x: how many ended below 1x and below 2x."""
    touched = [o for o in obs if o["max"] >= UP_LEVELS[0]]
    if not touched:
        return None
    k = len(touched)
    return {"n": k, "below1": sum(1 for o in touched if o["end"] < 1) / k,
            "below2": sum(1 for o in touched if o["end"] < 2) / k}


def age_bucket(age):
    for label, lo, hi in AGE_BUCKETS:
        if age >= lo and (hi is None or age < hi):
            return label


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def mult(x):
    return "-" if x is None else f"{x:.2f}x"


def liquid(obs, level):
    return [o for o in obs if o["vol30"] >= level]


def level_name(level):
    return "none" if level == 0 else f"{level:,}"


def print_table(headers, rows):
    print("| " + " | ".join(headers) + " |")
    print("|" + "---|" * len(headers))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")


def report(obs_split, obs_raw, btc_mult, breaks):
    print("## Step 2b - base rates (descriptive, no strategy)")
    snaps = sorted(btc_mult)
    print(f"- Snapshots: {len(snaps)} (1st of each month, {date.fromordinal(snaps[0])} to {date.fromordinal(snaps[-1])}), each followed for {HORIZON_DAYS} days")
    print(f"- Observations: {len(obs_split)} coin-months from {len({o['symbol'] for o in obs_split})} pairs (after the reused-name split)")
    print(f"- 'lost 80%+' means the end multiple is 0.20x or lower. 'touched' means the best daily close in the window.")

    print("\n### Table 1 - all snapshots pooled, by liquidity level")
    rows = []
    for lv in LIQUIDITY_LEVELS:
        m = metrics(liquid(obs_split, lv))
        if m:
            rows.append([level_name(lv), m["n"], m["coins"], pct(m["delisted"]), pct(m["lost80"]), pct(m["fail"]),
                         pct(m["end5"]), pct(m["end10"]), pct(m["max5"]), pct(m["max10"]),
                         mult(m["median"]), mult(m["mean"]), pct(m["beat"])])
    print_table(["Min USDT/day", "Coin-months", "Coins", "Delisted in window", "Lost 80%+", "Fail incl. delisted",
                 "Ended 5x+", "Ended 10x+", "Touched 5x+", "Touched 10x+", "Median end", "Mean end", "Beat BTC"], rows)

    print("\n### Table 2 - by start year (market regimes differ a lot)")
    rows = []
    for lv in LIQUIDITY_LEVELS:
        for year in range(SNAP_FIRST.year, SNAP_LAST.year + 1):
            sub = [o for o in liquid(obs_split, lv) if date.fromordinal(o["snap"]).year == year]
            m = metrics(sub)
            btc_year = [btc_mult[s] for s in snaps if date.fromordinal(s).year == year]
            if m:
                rows.append([level_name(lv), year, m["n"], pct(m["lost80"]), pct(m["end5"]), pct(m["max5"]),
                             mult(m["median"]), pct(m["beat"]), mult(sum(btc_year) / len(btc_year))])
    print_table(["Min USDT/day", "Start year", "Coin-months", "Lost 80%+", "Ended 5x+", "Touched 5x+",
                 "Median end", "Beat BTC", "BTC avg end"], rows)

    print("\n### Table 3 - by coin age at the snapshot")
    rows = []
    for lv in LIQUIDITY_LEVELS:
        for label, lo, hi in AGE_BUCKETS:
            sub = [o for o in liquid(obs_split, lv) if age_bucket(o["age"]) == label]
            m = metrics(sub)
            if m:
                rows.append([level_name(lv), label, m["n"], pct(m["lost80"]), pct(m["end5"]), pct(m["max5"]), mult(m["median"])])
    print_table(["Min USDT/day", "Age", "Coin-months", "Lost 80%+", "Ended 5x+", "Touched 5x+", "Median end"], rows)

    print("\n### Table 4 - effect of the reused-name split")
    rows = []
    for lv in LIQUIDITY_LEVELS:
        for label, data in (("raw", obs_raw), ("split", obs_split)):
            m = metrics(liquid(data, lv))
            if m:
                rows.append([level_name(lv), label, m["n"], pct(m["end5"]), pct(m["end10"]), pct(m["max5"]), pct(m["max10"]), mult(m["mean"])])
    print_table(["Min USDT/day", "Series", "Coin-months", "Ended 5x+", "Ended 10x+", "Touched 5x+", "Touched 10x+", "Mean end"], rows)
    print("The split can also mislabel a real one-day pump of 5x or more as an ended coin. The list below shows what it cut.")

    print("\n### Table 5 - coins that touched 5x: how did they end?")
    rows = []
    for lv in LIQUIDITY_LEVELS:
        rt = round_trips(liquid(obs_split, lv))
        if rt:
            rows.append([level_name(lv), rt["n"], pct(rt["below1"]), pct(rt["below2"])])
    print_table(["Min USDT/day", "Coin-months that touched 5x", "Ended below 1x", "Ended below 2x"], rows)

    jumps = sorted((b for b in breaks if b["kind"] == "jump"), key=lambda b: -b["ratio"])
    gaps = [b for b in breaks if b["kind"] == "gap"]
    print(f"\n### Table 6 - series cut by the split rule: {len(jumps)} jumps of 5x+ in one day, {len(gaps)} data gaps")
    rows = [[b["symbol"], b["date"], f"{b['prev']:.6g}", f"{b['new']:.6g}", f"{b['ratio']:.1f}x",
             f"{b['vol_prev']:,.0f}", f"{b['vol_new']:,.0f}"] for b in jumps[:25]]
    print_table(["Pair", "Jump date", "Close before", "Close after", "Ratio", "USDT vol before", "USDT vol after"], rows)
    if len(jumps) > 25:
        print(f"(showing the 25 largest of {len(jumps)})")
    if gaps:
        print("\nData gaps: " + ", ".join(f"{b['symbol']} ({b['gap_days']} days, before {b['date']})" for b in gaps))

    print("\nReminders")
    print("- Windows overlap (a new one starts every month), so coin-months are not independent. There are only about 4 independent market regimes, see Table 2.")
    print("- Liquidity uses Binance volume, not Kraken's. The universe is Binance-listed coins only, so real failure rates are higher.")
    print("- Costs are ignored here. These are base rates, not a strategy.")


def main(price_dir=PRICE_DIR, obs_path=OBS_PATH):
    files = sorted(glob.glob(os.path.join(price_dir, "*.csv")))
    if not files:
        print("No price files found. Run fetch_prices.py first.")
        return
    series = {os.path.basename(p)[:-4]: load_series(p) for p in files}
    if "BTCUSDT" not in series:
        print("BTCUSDT is missing from the price files, so there is no baseline.")
        return
    snapshots = snapshot_ordinals()
    b_ords, b_close, _ = series["BTCUSDT"]
    btc_mult = btc_multiples(b_ords, b_close, snapshots)

    obs_split, obs_raw, breaks = [], [], []
    for symbol, (ords, close, qv) in series.items():
        segs, brk = make_segments(symbol, ords, close, qv, split=True)
        breaks.extend(brk)
        for seg in segs:
            obs_split.extend(segment_observations(seg, snapshots, btc_mult))
        raw_segs, _ = make_segments(symbol, ords, close, qv, split=False)
        obs_raw.extend(segment_observations(raw_segs[0], snapshots, btc_mult))

    with open(obs_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(OBS_FIELDS)
        for o in sorted(obs_split, key=lambda o: (o["snap"], o["segment"])):
            w.writerow([date.fromordinal(o["snap"]).isoformat(), o["symbol"], o["segment"], o["age"],
                        o["vol30"], o["entry"], o["end"], o["max"], o["min"], int(o["delisted"])])
    report(obs_split, obs_raw, btc_mult, breaks)
    print(f"\nObservations saved to {obs_path}")


if __name__ == "__main__":
    main()