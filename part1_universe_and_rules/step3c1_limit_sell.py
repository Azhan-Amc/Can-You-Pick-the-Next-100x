"""
Step 3c-1 - Would resting limit sells at 2x / 3x / 5x / 10x have beaten selling after a close past the target, or just holding?

The rules are those fixed in the header of step3c1_needed.py before any hourly data existed. Summary:
  Base       : Step 4c unchanged (universe, 48 monthly cohorts 2020-01 to 2023-12, 12 sleeves, entry at the open of the 1st, 12 months,
               costs 0.8% / 1.6% / 2.4% round trip, dead coins sold at last close less 30%).
  Limit sell : placed at entry at T x entry price. Reached only if the daily high >= 1.01 x T x entry. The FIRST such day is the only
               fill attempt: add up the traded value of every hour that day whose high >= the trigger (a missing hour or a missing
               day counts as zero). Filled at the limit T x entry, with cash from that day, if the sum >= 20 x N, N = 100 USDT (main)
               or 1,000 USDT (sensitivity). If the attempt fails, or the first close >= T x entry comes first, the Step 4c close rule
               applies (sold at the next open after the first close >= T x entry), else the position runs to expiry.
  Compared   : the close rule alone for the same T, the 12-month hold, BTC on the same sleeves, and the Step 3 basket and BTC buy and
               hold as references.
  Extra      : dead coins at 0% / 30% / 100% loss, no memes, 20 random coins per cohort (100 runs, seed 12345), fill rate by year.
  Pass test  : a rung counts only if all six are yes (see Table 7).

Reads data/prices/*.csv and data/hourly/*.csv. No network. Nothing from 2025 on is loaded.

Usage
  python step3c1_limit_sell.py
"""
import csv
import os
import random
from collections import Counter
from datetime import date
from statistics import median

import momentum_backtest as mb
import step3c_census as c3
import step4c_target_exit as sc

PRICE_DIR = mb.PRICE_DIR
HOURLY_DIR = os.path.join("data", "hourly")
POS_PATH = os.path.join("data", "step3c1_positions.csv")
START, END = sc.START, sc.END
RUNGS = (2.0, 3.0, 5.0, 10.0)
THROUGH = 1.01
FILL_MULT = 20
SIZES = (100.0, 1000.0)
COSTS, MID = sc.COSTS, sc.MID
HAIRCUT, HAIRCUTS = sc.HAIRCUT, sc.HAIRCUTS
GAP_TOL, SEED, N_RUNS, SUBSET = sc.GAP_TOL, sc.SEED, sc.N_RUNS, sc.SUBSET
BTC_ID = sc.BTC_ID

# variant index: 0-3 limit N=100, 4-7 limit N=1000, 8-11 close rule alone, 12 hold
LIM100 = {T: i for i, T in enumerate(RUNGS)}
LIM1000 = {T: 4 + i for i, T in enumerate(RUNGS)}
CLOSE = {T: 8 + i for i, T in enumerate(RUNGS)}
HOLD = 12
NV = 13
NAMES = ([f"{T:g}x limit sell (N=100)" for T in RUNGS] + [f"{T:g}x limit sell (N=1,000)" for T in RUNGS] +
         [f"{T:g}x close rule alone" for T in RUNGS] + ["No target (hold 12 months)"])


def load_hourly(hourly_dir, symbol, cache):
    """{ordinal: [(high, quote_volume), ...]} for the days saved for one symbol."""
    if symbol not in cache:
        out = {}
        path = os.path.join(hourly_dir, symbol + ".csv")
        if os.path.exists(path):
            with open(path, newline="") as f:
                for r in csv.DictReader(f):
                    o = date.fromisoformat(r["date"]).toordinal()
                    if o > END:
                        raise RuntimeError(f"{symbol} hourly data has {r['date']}: the locked period must not be used")
                    out.setdefault(o, []).append((float(r["high"]), float(r["quote_volume"])))
        cache[symbol] = out
    return cache[symbol]


def fill_test(hours, trigger, size):
    """(filled?, reason). hours = list of (high, quote_volume) for that day, or None when there is no hourly data."""
    if not hours:
        return False, "no hourly data"
    if max(h for h, _ in hours) < trigger:
        return False, "hourly highs below trigger"
    traded = sum(v for h, v in hours if h >= trigger)
    return (traded >= FILL_MULT * size), ("ok" if traded >= FILL_MULT * size else "too thin")


def outcomes(seg, d, E, hi, hours):
    """Path of price/entry per day, and for each of the 13 variants (kind, raw exit multiple, last open day, first cash day or None).
    Also, per rung, what happened to the fill attempt."""
    L = E - d
    o, c, op = seg["ords"], seg["close"], seg["open"]
    n = len(o)
    k0 = seg["idx"][d]
    entry = op[k0]
    R, ks = [None] * L, [None] * L
    k, last_j = k0, 0
    while k < n and o[k] < E:
        j = o[k] - d
        R[j], ks[j], last_j = c[k] / entry, k, j
        k += 1
    prev = R[0]
    for j in range(L):
        if R[j] is None:
            R[j] = prev
        else:
            prev = R[j]
    m_exp = op[k] / entry if k < n and o[k] - E <= GAP_TOL else None
    data_days = [j for j in range(L) if ks[j] is not None]

    def close_rule(T):
        hit = next((j for j in data_days if R[j] >= T), None)
        if hit is not None:
            kk = ks[hit] + 1
            if kk < n and o[kk] == o[ks[hit]] + 1:
                jn = o[kk] - d
                return ("hit", op[kk] / entry, hit, jn if jn < L else None)
            return ("stopped", R[hit], hit - 1, hit)
        if m_exp is not None:
            return ("expiry", m_exp, L - 1, None)
        return ("stopped", R[last_j], last_j - 1, last_j)

    outs = [None] * NV
    info = {}
    for T in RUNGS:
        cr = close_rule(T)
        outs[CLOSE[T]] = cr
        jc = next((j for j in data_days if R[j] >= T), None)
        trigger = THROUGH * T * entry
        ja = next((j for j in data_days if hi.get(d + j, 0.0) >= trigger), None)
        attempt = ja is not None and (jc is None or ja <= jc)
        res = {"attempt": attempt, "ja": ja if attempt else None, "f100": False, "f1000": False, "reason": "no attempt"}
        outs[LIM100[T]] = outs[LIM1000[T]] = cr
        if attempt:
            hrs = hours.get(d + ja)
            ok100, reason = fill_test(hrs, trigger, SIZES[0])
            ok1000, _ = fill_test(hrs, trigger, SIZES[1])
            res.update({"f100": ok100, "f1000": ok1000, "reason": reason})
            if ok100:
                outs[LIM100[T]] = ("hit", T, ja - 1, ja)
            if ok1000:
                outs[LIM1000[T]] = ("hit", T, ja - 1, ja)
        info[T] = res
    outs[HOLD] = ("expiry", m_exp, L - 1, None) if m_exp is not None else ("stopped", R[last_j], last_j - 1, last_j)
    return R, outs, info


def build_cohorts(segs, price_dir=PRICE_DIR, hourly_dir=HOURLY_DIR):
    raw, hcache, cohorts = {}, {}, []
    for y in range(2020, 2024):
        for m in range(1, 13):
            d, E = date(y, m, 1).toordinal(), date(y + 1, m, 1).toordinal()
            L = E - d
            accs = {name: [sc.new_acc(L) for _ in range(NV)] for name in ("all", "nomeme", "btc")}
            positions = []
            for sid in sc.eligible(segs, d):
                s = segs[sid]
                sym = s["symbol"]
                if sym not in raw:
                    raw[sym] = {o_: v[1] for o_, v in c3.load_highs(price_dir, sym).items()}
                R, outs, info = outcomes(s, d, E, raw[sym], load_hourly(hourly_dir, sym, hcache))
                meme = sym[:-4] in mb.MEME_BASES
                for name in ["all"] + ([] if meme else ["nomeme"]) + (["btc"] if sid == BTC_ID else []):
                    for vi, out in enumerate(outs):
                        sc.add_to_acc(accs[name][vi], R, out)
                positions.append({"sid": sid, "symbol": sym, "meme": meme, "kind": [x[0] for x in outs], "m": [x[1] for x in outs],
                                  "info": info, "year": y})
            cohorts.append({"d": d, "E": E, "L": L, "sleeve": m - 1, "year": y, "month": m, "positions": positions,
                            "sets": {name: [sc.finish_acc(a, L) for a in lst] for name, lst in accs.items()}})
    return cohorts


def subset_final(cohorts, cs, h, rng):
    k = (1 - cs) ** 2
    sleeves = [[1.0 / sc.N_SLEEVES] * NV for _ in range(sc.N_SLEEVES)]
    for c in sorted(cohorts, key=lambda c: c["d"]):
        pos = c["positions"]
        if not pos:
            continue
        pick = pos if len(pos) <= SUBSET else [pos[i] for i in rng.sample(range(len(pos)), SUBSET)]
        for vi in range(NV):
            sleeves[c["sleeve"]][vi] *= k * sum(sc.eff(p["kind"][vi], p["m"][vi], h) for p in pick) / len(pick)
    return [sum(s[vi] for s in sleeves) for vi in range(NV)]


def pct(x, d=1):
    return sc.pct(x, d)


def mult(x):
    return sc.mult(x)


def fill_stats(cohorts, T, year=None):
    pos = [p for c in cohorts for p in c["positions"] if year is None or p["year"] == year]
    att = [p for p in pos if p["info"][T]["attempt"]]
    return len(pos), len(att), sum(1 for p in att if p["info"][T]["f100"]), sum(1 for p in att if p["info"][T]["f1000"]), att


def report(segs, price_dir=PRICE_DIR, hourly_dir=HOURLY_DIR, n_runs=N_RUNS, pos_path=POS_PATH):
    cohorts = build_cohorts(segs, price_dir, hourly_dir)
    cs_list = [c / 2 for c in COSTS]
    npos = sum(len(c["positions"]) for c in cohorts)
    print(f"\n## Step 3c-1 - Resting limit sells against the close rule and the hold ({len(cohorts)} cohorts, {npos} positions, entries 2020-01 to 2023-12)")

    print("\n### Table 1 - Fill attempts (first day the high traded 1% through the limit, before any close at or above the target)")
    print("| Rung | Positions | Attempts | Filled, N=100 | Fill rate, N=100 | Filled, N=1,000 | Fill rate, N=1,000 | "
          "Failed: too thin | Failed: no hourly data | Failed: hourly highs below trigger |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    rates = {}
    for T in RUNGS:
        n, a, f1, f2, att = fill_stats(cohorts, T)
        rc = Counter(p["info"][T]["reason"] for p in att)
        rates[T] = f1 / a if a else 0.0
        print(f"| {T:g}x | {n} | {a} | {f1} | {pct(f1 / a) if a else 'n/a'} | {f2} | {pct(f2 / a) if a else 'n/a'} | "
              f"{rc['too thin']} | {rc['no hourly data']} | {rc['hourly highs below trigger']} |")
    print("\nFill rate (N=100) by entry year")
    print("| Rung | 2020 | 2021 | 2022 | 2023 |")
    print("|---|---|---|---|---|")
    for T in RUNGS:
        cells = []
        for y in range(2020, 2024):
            _, a, f1, _, _ = fill_stats(cohorts, T, y)
            cells.append(f"{pct(f1 / a, 0)} ({f1}/{a})" if a else "n/a")
        print(f"| {T:g}x | " + " | ".join(cells) + " |")

    series = {}
    for vi in range(NV):
        for ci, cs in enumerate(cs_list):
            series[(vi, ci)] = sc.account(cohorts, "all", vi, cs, HAIRCUT)
    btc_s = {ci: sc.account(cohorts, "btc", HOLD, cs, HAIRCUT) for ci, cs in enumerate(cs_list)}
    ref_basket = {ci: mb.basket_equity(segs, cs) for ci, cs in enumerate(cs_list)}
    ref_btc = {ci: mb.run_equity([(BTC_ID, START, END, "close")], segs, cs, slots=1) for ci, cs in enumerate(cs_list)}

    def row(label, ci, s):
        dd, uw = sc.dd_stats(s)
        wdd, wuw = sc.dd_stats(s, sc.W_LO, sc.W_HI)
        return f"| {label} | {pct(COSTS[ci])} | {mult(s[-1])} | {pct(dd)} | {uw} | {pct(sc.window_return(s))} | {pct(wdd)} | {wuw} |"

    print("\n### Table 2 - Compounded account (dead coins sold at last close less 30%)")
    print("Full period = 2020-01-01 to 2024-12-31 (cash ramp-up in 2020, drift into cash in 2024). Window = 2020-12 to 2023-12, when every sleeve is invested.")
    print("| Exit rule | Round-trip cost | Final account | Worst drop | Days underwater | Window return | Window worst drop | Window days underwater |")
    print("|---|---|---|---|---|---|---|---|")
    for T in RUNGS:
        for vi in (LIM100[T], CLOSE[T]):
            for ci in range(3):
                print(row(NAMES[vi], ci, series[(vi, ci)]))
    for ci in range(3):
        print(row(NAMES[HOLD], ci, series[(HOLD, ci)]))
    for ci in range(3):
        print(row("BTC only, same sleeves", ci, btc_s[ci]))
    for ci in range(3):
        print(row("Reference: Step 3 basket (always invested)", ci, ref_basket[ci]))
    for ci in range(3):
        print(row("Reference: BTC buy and hold (always invested)", ci, ref_btc[ci]))

    print("\n### Table 3 - Account return by calendar year (1.6% round trip; 2020 includes the ramp-up, 2024 the drift into cash)")
    print("| Exit rule | 2020 | 2021 | 2022 | 2023 | 2024 |")
    print("|---|---|---|---|---|---|")
    rows = [(NAMES[vi], series[(vi, MID)]) for vi in list(range(4)) + list(range(8, 13))]
    rows += [("BTC only, same sleeves", btc_s[MID]), ("Reference: Step 3 basket", ref_basket[MID]), ("Reference: BTC buy and hold", ref_btc[MID])]
    for label, s in rows:
        yr = sc.year_returns(s)
        print(f"| {label} | " + " | ".join(pct(yr[y]) for y in range(2020, 2025)) + " |")

    print("\n### Table 4 - Position outcomes at 1.6% round trip (every position, equal weight)")
    print("| Exit rule | Positions | Sold on reaching the target | Stopped trading | Mean multiple | Median multiple | Average cohort multiple | Below 1x | Lost 80% or more |")
    print("|---|---|---|---|---|---|---|---|---|")
    for vi in list(range(4)) + list(range(8, 13)):
        s = sc.position_stats(cohorts, vi, cs_list[MID], HAIRCUT)
        print(f"| {NAMES[vi]} | {s['n']} | {pct(s['hit']) if vi != HOLD else 'n/a'} | {pct(s['stopped'])} | {mult(s['mean'])} | "
              f"{mult(s['median'])} | {mult(s['cohort_mean'])} | {pct(s['below1'])} | {pct(s['lost80'])} |")

    print("\n### Table 5 - Sensitivity at 1.6% round trip: final account (limit N=100 / close rule alone / hold)")
    print("| Rung | Dead coins at last close | Dead coins at last close less 30% | Dead coins a total loss | Without memes (30%) |")
    print("|---|---|---|---|---|")
    sens = {}
    for vi in list(range(4)) + list(range(8, 13)):
        for h in HAIRCUTS:
            sens[(vi, h)] = series[(vi, MID)] if h == HAIRCUT else sc.account(cohorts, "all", vi, cs_list[MID], h)
    nm = {vi: sc.account(cohorts, "nomeme", vi, cs_list[MID], HAIRCUT) for vi in list(range(4)) + list(range(8, 13))}
    for T in RUNGS:
        cells = [f"{mult(sens[(LIM100[T], h)][-1])} / {mult(sens[(CLOSE[T], h)][-1])} / {mult(sens[(HOLD, h)][-1])}" for h in HAIRCUTS]
        print(f"| {T:g}x | " + " | ".join(cells) + f" | {mult(nm[LIM100[T]][-1])} / {mult(nm[CLOSE[T]][-1])} / {mult(nm[HOLD][-1])} |")

    print(f"\n### Table 6 - Practical size: {SUBSET} random coins per cohort ({n_runs} runs, seed {SEED}), final account: median (5th to 95th percentile)")
    print("| Exit rule | Round-trip cost | Limit sell (N=100) | Close rule alone | Hold 12 months |")
    print("|---|---|---|---|---|")
    sub_med = {}
    for ci, cs in enumerate(cs_list):
        runs = [subset_final(cohorts, cs, HAIRCUT, random.Random(SEED + r)) for r in range(n_runs)]
        q = lambda vi, p: sorted(r[vi] for r in runs)[int(p * (n_runs - 1))]
        for T in RUNGS:
            cells = []
            for vi in (LIM100[T], CLOSE[T], HOLD):
                sub_med[(vi, ci)] = median(r[vi] for r in runs)
                cells.append(f"{mult(sub_med[(vi, ci)])} ({mult(q(vi, 0.05))} to {mult(q(vi, 0.95))})")
            print(f"| {T:g}x | {pct(COSTS[ci])} | " + " | ".join(cells) + " |")

    print("\n### Table 7 - Pass test written before the run (a rung counts only if every line is yes)")
    print("| Rung | 1. Beats the close rule alone (full period and window) | 2. Window return above hold's and smaller worst drop than hold's | "
          "3. Above 1.0x at 2.4% | 4. Beats the close rule alone with N=1,000 | 5. At least 60% of attempts filled (N=100) | "
          "6. 20-coin median above 1.0x and above hold's | Verdict |")
    print("|---|---|---|---|---|---|---|---|")
    yn = lambda b: "yes" if b else "no"
    hold16 = series[(HOLD, MID)]
    hold_dd = sc.dd_stats(hold16)[0]
    for T in RUNGS:
        l16, c16 = series[(LIM100[T], MID)], series[(CLOSE[T], MID)]
        k1 = l16[-1] > c16[-1] and sc.window_return(l16) > sc.window_return(c16)
        k2 = sc.window_return(l16) > sc.window_return(hold16) and sc.dd_stats(l16)[0] > hold_dd
        k3 = series[(LIM100[T], 2)][-1] > 1.0
        k4 = series[(LIM1000[T], MID)][-1] > c16[-1]
        k5 = rates[T] >= 0.60
        k6 = sub_med[(LIM100[T], MID)] > 1.0 and sub_med[(LIM100[T], MID)] > sub_med[(HOLD, MID)]
        print(f"| {T:g}x | {yn(k1)} | {yn(k2)} | {yn(k3)} | {yn(k4)} | {yn(k5)} | {yn(k6)} | {'PASS' if all((k1, k2, k3, k4, k5, k6)) else 'FAIL'} |")
    print("\nReading: a PASS would describe 2020-2024 on Binance-listed coins with a rule of thumb for fills, not a fill record. "
          "Kraken availability, order minimums, the halal screen and the locked 2025-2026 test all remain.")

    os.makedirs(os.path.dirname(pos_path) or ".", exist_ok=True)
    with open(pos_path, "w", newline="") as f:
        w = csv.writer(f)
        head = ["entry_date", "symbol"]
        for T in RUNGS:
            head += [f"{T:g}x_limit100_kind", f"{T:g}x_limit100_multiple", f"{T:g}x_attempt"]
        head += ["hold_kind", "hold_multiple"]
        w.writerow(head)
        for c in cohorts:
            for p in c["positions"]:
                r = [date.fromordinal(c["d"]).isoformat(), p["symbol"]]
                for T in RUNGS:
                    r += [p["kind"][LIM100[T]], f"{p['m'][LIM100[T]]:.6g}", p["info"][T]["reason"]]
                r += [p["kind"][HOLD], f"{p['m'][HOLD]:.6g}"]
                w.writerow(r)
    print(f"\nEvery position is saved in {pos_path}.")
    return cohorts


def main(price_dir=PRICE_DIR, hourly_dir=HOURLY_DIR, n_runs=N_RUNS, pos_path=POS_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    if not os.path.isdir(hourly_dir) or not any(n.endswith(".csv") for n in os.listdir(hourly_dir)):
        print(f"No hourly files found in {hourly_dir}. Run step3c1_needed.py and fetch_hourly.py first.")
        return
    segs = mb.load_universe(price_dir)
    b = segs.get(BTC_ID)
    if b is None or b["ords"][0] > START - sc.REGIME_DAYS - 1 or b["ords"][-1] < END:
        print("BTCUSDT must cover 2019-06 to 2024-12-31 without a cut. Stopping.")
        return
    report(segs, price_dir, hourly_dir, n_runs, pos_path)


if __name__ == "__main__":
    main()
