"""
Step 4a - Study the big pumps. DESCRIPTIVE ONLY: no trading rule, no portfolio.

Questions
  1. What does a "big pump" look like once it has happened (how fast, how much is given back)?
  2. Before the pump, did the coin look different from the others? Which starting traits go with
     a higher chance of touching 5x, and which go with a higher chance of losing 80% or more?

Reads data/prices/*.csv. No network. Writes data/step4a_obs.csv (reused by the next step).

Fixed BEFORE looking at any result
  Snapshots   : the 1st of each month, 2020-01 to 2023-12 (same as Step 2b). Each looks 365 days ahead.
                Nothing from 2025 on is used.
  Universe    : listed at least 90 days, median traded value at least 100,000 USDT/day over the last 30 days.
                (Brand-new listings are not studied here: they have no history to measure.)
  Labels      : "touched 5x" = highest daily close in the next 365 days is 5x the entry close or more.
                "failed"     = ended 365 days later at 0.2x or less, or stopped trading before that.
  Traits (9)  : 30-day return, 90-day return, 365-day return (coins listed 365+ days only), price vs its
                365-day high, price vs its 90-day low, 30-day volatility, volume trend (last 30 days vs the 60
                before), traded value (log), age (log). All use data up to the snapshot close only.
  Ranking     : each trait is ranked among the coins of the SAME month and cut in 5 equal groups (Q1 lowest,
                Q5 highest). That removes the market-wide mood and compares coins with each other.
  Periods     : A = snapshots 2020-01 to 2021-12, B = snapshots 2022-01 to 2023-12. A trait is looked at only
                as evidence if it also shows in B.
  Rule for "consistent": the Q5-minus-Q1 gap in the touched-5x rate has the same sign in A and in B, and in each
                period it is at least 2x its own noise (sqrt of the two standard errors squared and added).
                Anything else is treated as noise.
  Caveats     : monthly snapshots overlap (one long pump appears in several of them), so the noise figures are
                too small, not too big. 9 traits x 2 periods = 18 looks; a few will pass by luck.

Usage
  python step4a_pump_study.py
"""
import csv
import math
import os
from bisect import bisect_left, bisect_right
from datetime import date
from statistics import median, pstdev

import base_rates as br

PRICE_DIR = br.PRICE_DIR
OBS_PATH = os.path.join("data", "step4a_obs.csv")
MIN_AGE = 90
MIN_VOL = 100_000
UP = 5.0
LOSS = 0.2
SPLIT = date(2022, 1, 1).toordinal()
N_GROUPS = 5
FEATURES = [
    ("ret_30", "30-day return"),
    ("ret_90", "90-day return"),
    ("ret_365", "365-day return (coins listed 365+ days)"),
    ("dist_high", "price vs 365-day high (1.0 = at the high)"),
    ("runup_low", "price vs 90-day low (1.0 = at the low)"),
    ("vol_30d", "30-day volatility of daily moves"),
    ("vol_trend", "volume trend (last 30 days vs the 60 before)"),
    ("log_volume", "traded value per day (log10 USDT)"),
    ("log_age", "age (log10 days)"),
]
FEATURE_KEYS = [k for k, _ in FEATURES]
OBS_FIELDS = (["snapshot", "symbol", "segment"] + FEATURE_KEYS +
              ["end_mult", "max_mult", "delisted", "days_to_5x", "touched", "failed"])


def back_index(ords, i, days, tol=3):
    """Index of the day `days` before ords[i] (within `tol` days), or None."""
    target = ords[i] - days
    j = bisect_left(ords, target)
    if j >= i or ords[j] - target > tol:
        return None
    return j


def features(seg, i):
    """The nine traits at index i, or None if the coin lacks the history (needs 30 and 90 days back)."""
    o, c, q = seg["ords"], seg["close"], seg["qv"]
    j30, j90, j365 = back_index(o, i, 30), back_index(o, i, 90), back_index(o, i, 365)
    if j30 is None or j90 is None:
        return None
    last = q[max(0, i - 29): i + 1]
    prev = q[max(0, i - 89): max(0, i - 29)]
    if not prev or median(prev) <= 0:
        return None
    start = j365 if j365 is not None else 0
    rets = [math.log(c[k] / c[k - 1]) for k in range(j30 + 1, i + 1)]
    if len(rets) < 10:
        return None
    return {
        "ret_30": c[i] / c[j30] - 1,
        "ret_90": c[i] / c[j90] - 1,
        "ret_365": c[i] / c[j365] - 1 if j365 is not None else None,
        "dist_high": c[i] / max(c[start: i + 1]),
        "runup_low": c[i] / min(c[j90: i + 1]),
        "vol_30d": pstdev(rets),
        "vol_trend": median(last) / median(prev),
        "log_volume": math.log10(median(last)),
        "log_age": math.log10(o[i] - o[0]),
    }


def segment_rows(seg, snapshots):
    out = []
    o, c, q = seg["ords"], seg["close"], seg["qv"]
    for s in snapshots:
        i = bisect_left(o, s)
        if i >= len(o) or o[i] != s:
            continue
        if s - o[0] < MIN_AGE or median(q[max(0, i - 29): i + 1]) < MIN_VOL:
            continue
        f = features(seg, i)
        if f is None:
            continue
        end, mx, mn, delisted = br.window_stats(o, c, i, s)
        jend = bisect_right(o, s + br.HORIZON_DAYS) - 1
        days_to_5x = None
        for k in range(i + 1, jend + 1):
            if c[k] / c[i] >= UP:
                days_to_5x = o[k] - s
                break
        row = {"snap": s, "symbol": seg["symbol"], "segment": seg["id"], "end": end, "max": mx,
               "delisted": delisted, "days_to_5x": days_to_5x,
               "touched": mx >= UP, "failed": end <= LOSS or delisted}
        row.update(f)
        out.append(row)
    return out


def assign_groups(rows):
    """Adds row['g_<trait>'] = 0..4 : the group of the coin among its own month's coins."""
    by_snap = {}
    for r in rows:
        by_snap.setdefault(r["snap"], []).append(r)
    for snap_rows in by_snap.values():
        for key in FEATURE_KEYS:
            have = sorted((r for r in snap_rows if r[key] is not None), key=lambda r: (r[key], r["segment"]))
            n = len(have)
            for pos, r in enumerate(have):
                r["g_" + key] = min(N_GROUPS - 1, pos * N_GROUPS // n)
            for r in snap_rows:
                if r[key] is None:
                    r["g_" + key] = None


def rate(rows, field):
    return sum(1 for r in rows if r[field]) / len(rows) if rows else None


def se(p, n):
    return math.sqrt(p * (1 - p) / n) if n else None


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def period_rows(rows, a):
    return [r for r in rows if (r["snap"] < SPLIT) == a]


def group_stats(rows, key):
    out = []
    for g in range(N_GROUPS):
        sub = [r for r in rows if r.get("g_" + key) == g]
        out.append({"n": len(sub), "touched": rate(sub, "touched"), "failed": rate(sub, "failed")})
    return out


def spread_verdict(sa, sb):
    """Same sign in A and B, and each at least 2x its noise. Returns (gap_a, gap_b, verdict)."""
    def gap(s):
        lo, hi = s[0], s[-1]
        if not lo["n"] or not hi["n"]:
            return None, None
        d = hi["touched"] - lo["touched"]
        noise = math.sqrt(se(lo["touched"], lo["n"]) ** 2 + se(hi["touched"], hi["n"]) ** 2)
        return d, noise
    da, na = gap(sa)
    db, nb = gap(sb)
    if da is None or db is None:
        return da, db, "not enough data"
    ok = da * db > 0 and abs(da) >= 2 * na and abs(db) >= 2 * nb
    return da, db, "CONSISTENT" if ok else "noise"


def report(rows):
    assign_groups(rows)
    a_rows, b_rows = period_rows(rows, True), period_rows(rows, False)
    coins = len({r["symbol"] for r in rows})
    print(f"\n## Step 4a - Study of the big pumps ({len(rows)} coin-months, {coins} coins, snapshots 2020-01 to 2023-12)")
    print(f"Universe: listed 90+ days and 100,000+ USDT/day. A = starts 2020-2021 ({len(a_rows)} obs), B = starts 2022-2023 ({len(b_rows)} obs).")

    print("\n### Table 1 - Base rates in this universe")
    print("| Period | Observations | Touched 5x | Ended at 5x or more | Failed (0.2x or less, or stopped trading) |")
    print("|---|---|---|---|---|")
    for name, sub in (("A: 2020-2021", a_rows), ("B: 2022-2023", b_rows), ("All", rows)):
        ended = sum(1 for r in sub if r["end"] >= UP) / len(sub) if sub else None
        print(f"| {name} | {len(sub)} | {pct(rate(sub, 'touched'))} | {pct(ended)} | {pct(rate(sub, 'failed'))} |")

    print("\n### Table 2 - Anatomy of the pumps (observations that touched 5x)")
    print("| Period | Observations | Different coins | Median days to the first 5x close | Median share of the peak still held after 365 days | Ended below the entry price | Ended below 2x | Ended 5x or more |")
    print("|---|---|---|---|---|---|---|---|")
    for name, sub in (("A: 2020-2021", a_rows), ("B: 2022-2023", b_rows), ("All", rows)):
        t = [r for r in sub if r["touched"]]
        if not t:
            print(f"| {name} | 0 | | | | | | |")
            continue
        held = median(r["end"] / r["max"] for r in t)
        print(f"| {name} | {len(t)} | {len({r['symbol'] for r in t})} | {median(r['days_to_5x'] for r in t):.0f} | "
              f"{pct(held, 0)} | {pct(sum(1 for r in t if r['end'] < 1) / len(t))} | "
              f"{pct(sum(1 for r in t if r['end'] < 2) / len(t))} | {pct(sum(1 for r in t if r['end'] >= UP) / len(t))} |")

    print("\n### Table 3 - Traits at the snapshot, by group among the same month's coins")
    print("Q1 = lowest fifth of the month, Q5 = highest fifth. T5 = share that touched 5x (plus or minus ~95% noise), F = share that failed.")
    summary = []
    for key, label in FEATURES:
        sa, sb = group_stats(a_rows, key), group_stats(b_rows, key)
        print(f"\n**{label}**\n")
        print("| Group | A: n | A: T5 | A: F | B: n | B: T5 | B: F |")
        print("|---|---|---|---|---|---|---|")
        for g in range(N_GROUPS):
            def cell(s):
                if not s[g]["n"]:
                    return "0 | n/a | n/a"
                half = 1.96 * se(s[g]["touched"], s[g]["n"])
                return f"{s[g]['n']} | {pct(s[g]['touched'])} (+/-{half * 100:.1f}) | {pct(s[g]['failed'])}"
            print(f"| Q{g + 1} | {cell(sa)} | {cell(sb)} |")
        summary.append((label, spread_verdict(sa, sb), sa, sb))

    print("\n### Table 4 - Summary: does the trait show up in both periods?")
    print("| Trait | A: Q5 minus Q1 touched-5x | B: Q5 minus Q1 touched-5x | Verdict | Q5 minus Q1 failed (A / B) |")
    print("|---|---|---|---|---|")
    for label, (da, db, verdict), sa, sb in summary:
        def fg(s):
            return "n/a" if not s[0]["n"] or not s[-1]["n"] else f"{(s[-1]['failed'] - s[0]['failed']) * 100:+.1f}"
        fmt = lambda d: "n/a" if d is None else f"{d * 100:+.1f} pts"
        print(f"| {label} | {fmt(da)} | {fmt(db)} | {verdict} | {fg(sa)} / {fg(sb)} pts |")
    print("\nReading: a trait counts as a lead only if it says CONSISTENT. Even then it is a description, not a trading rule.")


def main(price_dir=PRICE_DIR, obs_path=OBS_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    snaps = br.snapshot_ordinals()
    rows = []
    for name in sorted(os.listdir(price_dir)):
        if not name.endswith(".csv"):
            continue
        symbol = name[:-4]
        ords, close, qv = br.load_series(os.path.join(price_dir, name))
        if ords and ords[-1] > date(2024, 12, 31).toordinal():
            raise RuntimeError(f"{name} has data after 2024-12-31: the locked period must not be used")
        segs, _ = br.make_segments(symbol, ords, close, qv, split=True)
        for sg in segs:
            rows += segment_rows(sg, snaps)
    if not rows:
        print("No coin-months met the universe rule.")
        return
    report(rows)
    os.makedirs(os.path.dirname(obs_path) or ".", exist_ok=True)
    with open(obs_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(OBS_FIELDS)
        for r in rows:
            w.writerow([date.fromordinal(r["snap"]).isoformat(), r["symbol"], r["segment"]] +
                       ["" if r[k] is None else f"{r[k]:.6g}" for k in FEATURE_KEYS] +
                       [f"{r['end']:.6g}", f"{r['max']:.6g}", int(r["delisted"]),
                        "" if r["days_to_5x"] is None else r["days_to_5x"], int(r["touched"]), int(r["failed"])])
    print(f"\nEvery coin-month with its traits and outcome is saved in {obs_path}.")


if __name__ == "__main__":
    main()
