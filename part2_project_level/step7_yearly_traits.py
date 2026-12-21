"""
Step 7 - Yearly research: which traits at entry go with a bigger peak, judged INSIDE each entry year?

Why yearly: Step 6 showed that the year of entry decides most of the outcome (5x peaks: 56-75% of 2020 entries, 2-3% of 2022 entries).
So every trait is compared only with projects that entered in the SAME calendar year, and a trait counts only if the same pattern
shows year after year, not only in 2020.

Reads data/prices/*.csv. No network. Writes data/step7_traits.csv. Nothing from 2025 on is used.

Fixed BEFORE looking at any result
  Projects     : the Step 6 projects (first segment of each USDT pair, started trading after 2017-09-01), entered 90 days after they
                 started trading at that day's close; outcome = peak close in the next 365 days over the entry close (Step 6 rules).
  Entry year   : calendar year of the entry day. Years with fewer than 30 projects that have the trait are not used for that trait.
  Traits (8), all from data up to the entry close:
                 log_price     log10 of the entry close
                 log_value     log10 of the median traded value (USDT/day) over the last 30 days
                 ret_7_90      entry close over the close on day 7, minus 1 (what happened after the launch week)
                 ret_30        entry close over the close 30 days earlier, minus 1
                 vol_30        standard deviation of daily log returns over the last 30 days
                 vol_trend     median traded value of the last 30 days over the median of days 1 to 30
                 dist_high     entry close over the highest close since the project started
                 btc_ret_90    BTC's return over the same 90 days (market mood at entry; differs only by entry date)
  Outcome      : log of the peak multiple. Ranks are used everywhere, so a few giant winners cannot decide the result.
  Sets         : ALL projects, and LIQUID (median traded value of 1,000,000+ USDT/day over the last 30 days at entry), the tradable ones.
  Statistics   : (1) per entry year: Spearman rank correlation between the trait and the outcome.
                 (2) pooled within-year statistic S: ranks are taken inside each year and scaled to mean 0 and standard deviation 1;
                     S = average over all projects of (trait rank score x outcome rank score). p-value from 5,000 shuffles of the
                     outcome inside each year (seed 12345), two-sided.
                 (3) leave-one-year-out: S recomputed with each year removed in turn.
  A trait PASSES in a set only if ALL of these hold:
                 a. at least 3 usable years, and the yearly correlation has the same sign in all of them but at most one;
                 b. |S| is at least 0.10 and p is at most 0.005 (8 traits, so about 0.05 divided by 8);
                 c. with each year left out in turn, S keeps its sign and at least half of its size. (Leaving out 2020 must not kill it.)
  Gate         : a rule backtest (Step 8: buy at the entry rule, exit after the pump, costs, time-ordered) is justified only if at least one
                 trait passes in the LIQUID set. If a trait passes only in ALL, it describes projects we cannot trade in size.
  Also shown   : share of projects reaching 2x and 5x by trait tercile (within year), and a time-ordered check (the sign of the earlier
                 years' S against each later year's correlation). These do not change the verdicts.
  Variant count: 8 traits x 2 sets = 16 tests for the verdicts. Nothing is tuned.
  Limits       : about 400 projects in all, and only a handful of years; 2022 has very few winners; Binance-listed projects only;
                 no fundamentals (team, funding, unlocks) because no free point-in-time source exists; no halal screen; peaks are
                 closes, not sellable prices; the trait list is mine, not a search over thousands of features.

Usage
  python step7_yearly_traits.py
"""
import csv
import math
import os
import random
from bisect import bisect_left
from datetime import date
from statistics import median, pstdev

import momentum_backtest as mb
import step6_winner_rates as s6

PRICE_DIR = mb.PRICE_DIR
OUT_PATH = os.path.join("data", "step7_traits.csv")
BTC_ID = "BTCUSDT#0"
AGE = 90
TOL = 5
MIN_YEAR_N = 30
N_PERM = 5000
SEED = 12345
P_MAX = 0.005
S_MIN = 0.10
TRAITS = [("log_price", "Price level (log10 of the close)"),
          ("log_value", "Traded value per day (log10 USDT)"),
          ("ret_7_90", "Return since day 7"),
          ("ret_30", "30-day return"),
          ("vol_30", "30-day volatility of daily moves"),
          ("vol_trend", "Volume trend (last 30 days vs days 1-30)"),
          ("dist_high", "Price vs its high since the start (1.0 = at the high)"),
          ("btc_ret_90", "BTC 90-day return at entry (market mood)")]
KEYS = [k for k, _ in TRAITS]
SETS = (("ALL", lambda r: True), ("LIQUID", lambda r: r["liquid"]))


def entry_traits(seg, btc):
    """Row for one project at entry age 90, or None. btc = (ordinals, closes) of BTC."""
    row = s6.measure(seg, AGE)
    if row is None:
        return None
    o, c, q = seg["ords"], seg["close"], seg["qv"]
    i = bisect_left(o, o[0] + AGE)
    i7 = bisect_left(o, o[0] + 7)
    i30 = bisect_left(o, o[i] - 30)
    t = {k: None for k in KEYS}
    t["log_price"] = math.log10(c[i])
    t["log_value"] = math.log10(max(median(q[max(0, i - 29): i + 1]), 1.0))
    if i7 < i and o[i7] - (o[0] + 7) <= TOL:
        t["ret_7_90"] = c[i] / c[i7] - 1
    if o[i30] - (o[i] - 30) <= 3 and i30 < i:
        t["ret_30"] = c[i] / c[i30] - 1
    rets = [math.log(c[k] / c[k - 1]) for k in range(max(1, i - 29), i + 1) if o[k] - o[k - 1] == 1]
    if len(rets) >= 15:
        t["vol_30"] = pstdev(rets)
    first = [v for oo, v in zip(o[: i + 1], q[: i + 1]) if 1 <= oo - o[0] <= 30]
    if first and median(first) > 0:
        t["vol_trend"] = median(q[max(0, i - 29): i + 1]) / median(first)
    t["dist_high"] = c[i] / max(c[: i + 1])
    bo, bc = btc
    j = bisect_left(bo, o[i])
    jb = bisect_left(bo, o[i] - AGE)
    if j < len(bo) and bo[j] == o[i] and jb < len(bo) and bo[jb] - (o[i] - AGE) <= 3:
        t["btc_ret_90"] = bc[j] / bc[jb] - 1
    row.update(t)
    row["year"] = row["entry"].year
    row["logpeak"] = math.log(row["peak"])
    return row


def collect(segs):
    kept, left_out = s6.projects(segs)
    b = segs[BTC_ID]
    btc = (b["ords"], b["close"])
    rows = [r for sym in sorted(kept) if (r := entry_traits(kept[sym], btc)) is not None]
    return rows


def ranks(xs):
    """Average ranks (1..n), ties share the mean rank."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def zscores(rk):
    n = len(rk)
    m = sum(rk) / n
    sd = math.sqrt(sum((r - m) ** 2 for r in rk) / n)
    return None if sd == 0 else [(r - m) / sd for r in rk]


def spearman(xs, ys):
    zx, zy = zscores(ranks(xs)), zscores(ranks(ys))
    if zx is None or zy is None:
        return None
    return sum(a * b for a, b in zip(zx, zy)) / len(xs)


def by_year(rows, key):
    out = {}
    for r in rows:
        if r[key] is not None:
            out.setdefault(r["year"], []).append(r)
    return {y: v for y, v in out.items() if len(v) >= MIN_YEAR_N}


def year_scores(grp, key):
    """{year: (trait z-scores, outcome z-scores)} for usable years; years where the trait or outcome is constant are dropped."""
    out = {}
    for y, rs in grp.items():
        zx, zy = zscores(ranks([r[key] for r in rs])), zscores(ranks([r["logpeak"] for r in rs]))
        if zx is not None and zy is not None:
            out[y] = (zx, zy)
    return out


def pooled_s(scores, skip=None):
    num, n = 0.0, 0
    for y, (zx, zy) in scores.items():
        if y == skip:
            continue
        num += sum(a * b for a, b in zip(zx, zy))
        n += len(zx)
    return num / n if n else None


def perm_p(scores, s_obs, n_perm, rng):
    ge = 0
    keys = list(scores)
    zys = {y: list(scores[y][1]) for y in keys}
    for _ in range(n_perm):
        num, n = 0.0, 0
        for y in keys:
            rng.shuffle(zys[y])
            num += sum(a * b for a, b in zip(scores[y][0], zys[y]))
            n += len(zys[y])
        if abs(num / n) >= abs(s_obs) - 1e-12:
            ge += 1
    return (ge + 1) / (n_perm + 1)


def judge(rows, key, n_perm=N_PERM, seed=SEED):
    grp = by_year(rows, key)
    sc = year_scores(grp, key)
    res = {"years": {}, "verdict": "not enough years"}
    for y, (zx, zy) in sc.items():
        res["years"][y] = (sum(a * b for a, b in zip(zx, zy)) / len(zx), len(zx))
    if len(sc) < 3:
        return res
    s = pooled_s(sc)
    p = perm_p(sc, s, n_perm, random.Random(seed))
    signs = [1 if v[0] > 0 else -1 for v in res["years"].values()]
    same = max(signs.count(1), signs.count(-1)) >= len(signs) - 1
    drops = {y: pooled_s(sc, skip=y) for y in sc}
    drop_ok = all(d is not None and d * s > 0 and abs(d) >= 0.5 * abs(s) for d in drops.values())
    ok = (same, abs(s) >= S_MIN and p <= P_MAX, drop_ok)
    res.update({"s": s, "p": p, "same": same, "drops": drops, "conds": ok, "verdict": "PASS" if all(ok) else "no"})
    return res


def terciles(rows, key):
    """Within each year, split projects with the trait into thirds by the trait; returns [rows of T1, T2, T3]."""
    out = [[], [], []]
    for y, rs in by_year(rows, key).items():
        order = sorted(rs, key=lambda r: (r[key], r["symbol"]))
        n = len(order)
        for pos, r in enumerate(order):
            out[min(2, pos * 3 // n)].append(r)
    return out


def pc(v, d=0):
    return "n/a" if v is None else f"{v * 100:.{d}f}%"


def sg(v, d=2):
    return "n/a" if v is None else f"{v:+.{d}f}"


def report(rows, n_perm=N_PERM, out_path=OUT_PATH):
    print(f"\n## Step 7 - Yearly trait study ({len(rows)} projects entered at age {AGE} days, outcome = peak close in the next 365 days)")
    years = sorted({r["year"] for r in rows})
    print("\n### Table 1 - Projects by entry year")
    print("| Entry year | Projects | Liquid at entry | Peak 2x or more | Peak 5x or more | Peak 10x or more |")
    print("|---|---|---|---|---|---|")
    for y in years:
        sub = [r for r in rows if r["year"] == y]
        print(f"| {y} | {len(sub)} | {sum(1 for r in sub if r['liquid'])} | {pc(sum(1 for r in sub if r['peak'] >= 2) / len(sub))} | "
              f"{pc(sum(1 for r in sub if r['peak'] >= 5) / len(sub))} | {pc(sum(1 for r in sub if r['peak'] >= 10) / len(sub))} |")

    results = {}
    for sname, flt in SETS:
        sub = [r for r in rows if flt(r)]
        for key, _ in TRAITS:
            results[(key, sname)] = judge(sub, key, n_perm)

    for sname, _ in SETS:
        print(f"\n### Table 2 ({sname}) - Rank correlation of each trait with the outcome, inside each entry year (n in brackets; years with under {MIN_YEAR_N} projects are blank)")
        print("| Trait | " + " | ".join(str(y) for y in years) + " |")
        print("|---|" + "---|" * len(years))
        for key, label in TRAITS:
            yr = results[(key, sname)]["years"]
            print(f"| {label} | " + " | ".join(f"{sg(yr[y][0])} ({yr[y][1]})" if y in yr else "" for y in years) + " |")

    print("\n### Table 3 - Verdicts (pooled within-year statistic S, shuffle p-value, leave-one-year-out)")
    print("| Trait | Set | S | p | Same sign in all but one year | Size and p pass | Leave-one-year-out holds | Smallest S with a year removed | Verdict |")
    print("|---|---|---|---|---|---|---|---|---|")
    yn = lambda b: "yes" if b else "no"
    for key, label in TRAITS:
        for sname, _ in SETS:
            j = results[(key, sname)]
            if "s" not in j:
                print(f"| {label} | {sname} | n/a | n/a | n/a | n/a | n/a | n/a | {j['verdict']} |")
                continue
            lo = min(j["drops"].values(), key=lambda d: abs(d)) if j["drops"] else None
            print(f"| {label} | {sname} | {sg(j['s'])} | {j['p']:.4f} | {yn(j['conds'][0])} | {yn(j['conds'][1])} | {yn(j['conds'][2])} | {sg(lo)} | {j['verdict']} |")

    print("\n### Table 4 - Peak by trait third, inside each year (T1 = lowest third of the trait, T3 = highest). Share reaching 2x / 5x, median peak")
    print("| Trait | Set | T1: 2x / 5x / median | T2: 2x / 5x / median | T3: 2x / 5x / median |")
    print("|---|---|---|---|---|")
    for key, label in TRAITS:
        for sname, flt in SETS:
            th = terciles([r for r in rows if flt(r)], key)
            cells = []
            for g in th:
                cells.append("n/a" if not g else f"{pc(sum(1 for r in g if r['peak'] >= 2) / len(g))} / {pc(sum(1 for r in g if r['peak'] >= 5) / len(g))} / {median(r['peak'] for r in g):.2f}x")
            print(f"| {label} | {sname} | " + " | ".join(cells) + " |")

    print("\n### Table 5 - Time-ordered check (information only): sign of S from earlier years against each later year's correlation (ALL set)")
    print("| Trait | " + " | ".join(f"{y} (from earlier years)" for y in years[2:]) + " |")
    print("|---|" + "---|" * len(years[2:]))
    for key, label in TRAITS:
        sc = year_scores(by_year(rows, key), key)
        cells = []
        for y in years[2:]:
            earlier = {yy: v for yy, v in sc.items() if yy < y}
            if y not in sc or len(earlier) < 2:
                cells.append("")
                continue
            s_prev = pooled_s(earlier)
            rho = sum(a * b for a, b in zip(*sc[y])) / len(sc[y][0])
            cells.append(f"{'hit' if s_prev * rho > 0 else 'miss'} ({sg(rho)})")
        print(f"| {label} | " + " | ".join(cells) + " |")

    print("\n### Table 6 - Gate written before the run")
    liquid = [k for k, _ in TRAITS if results[(k, 'LIQUID')]["verdict"] == "PASS"]
    allp = [k for k, _ in TRAITS if results[(k, 'ALL')]["verdict"] == "PASS"]
    print(f"- Traits passing in ALL: {', '.join(allp) or 'none'}")
    print(f"- Traits passing in LIQUID: {', '.join(liquid) or 'none'}")
    if liquid:
        print("Gate: PASS - a rule backtest (Step 8) is justified for the traits above.")
    elif allp:
        print("Gate: FAIL - the pattern shows only in projects we cannot trade in size. Step 7 ends here.")
    else:
        print("Gate: FAIL - no trait passes. Step 7 ends here.")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "started_trading", "entry_date", "entry_year", "liquid", "peak_multiple", "days_to_peak", "end_multiple"] + KEYS)
        for r in sorted(rows, key=lambda r: (r["entry"], r["symbol"])):
            w.writerow([r["symbol"], r["listed"].isoformat(), r["entry"].isoformat(), r["year"], int(r["liquid"]), f"{r['peak']:.4f}",
                        r["days_peak"], f"{r['end']:.4f}"] + ["" if r[k] is None else f"{r[k]:.6g}" for k in KEYS])
    print(f"\nEvery project and trait is saved in {out_path}.")
    return results


def main(price_dir=PRICE_DIR, out_path=OUT_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    if BTC_ID not in segs:
        print("BTCUSDT is missing. Stopping.")
        return
    report(collect(segs), N_PERM, out_path)


if __name__ == "__main__":
    main()
