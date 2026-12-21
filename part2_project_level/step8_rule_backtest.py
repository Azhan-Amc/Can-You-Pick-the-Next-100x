"""
Step 8 - Rule backtest of the two Step 7 traits: buy at day 90 only the cooled-off projects, exit by a fixed rule, with costs, in time order.

Reads data/prices/*.csv and uses Step 7's project table. No network. Writes data/step8_trades.csv. Nothing from 2025 on is used.

HONEST LIMIT, stated first: the DIRECTION of both traits (low is better) was learned from Step 7, which used the same 2019-2023 entries
that are tested here. So this is NOT a clean out-of-sample test of the idea. What is point-in-time is the SELECTION (see below) and the
costs. A clean test exists only in the locked 2025-2026 data, which is opened only if a rule passes here AND the points under "Before
anything is final" are done.

Fixed BEFORE looking at any result
  Universe     : Step 7 projects (entry at age 90 days) that are LIQUID at entry (median 30-day traded value 1,000,000+ USDT/day),
                 minus tokens that are not projects: PAX, USDS, USDSB, PAXG, SUSD, UST, BETH, WBTC, WBETH, BKRW, BNSOL.
                 (USTC, the renamed Terra coin, stays: it is a real project that collapsed.)
  Selection    : a project is bought if its trait value is in the LOWEST THIRD of the liquid projects that entered in the 365 days BEFORE
                 its own entry day (needs at least 15 of them, otherwise it is skipped). Only data known on the entry day is used.
                   Rule A: trait = return since day 7 (ret_7_90)      Rule B: trait = volume trend (vol_trend)
                 Baseline for each rule: ALL projects that were eligible for that rule (bought regardless of the trait).
  Entry        : the entry-day close (day 90), one equal position per project. Positions do not interact (no portfolio sizing here).
  Exits (both fixed, tested separately; checked on daily closes, sold at that day's close):
                 HOLD  : sell at the last close on or before day 365 after entry.
                 TRAIL : sell at the first close that is 35% or more below the highest close since entry (the entry close counts as the
                         first high); if never triggered, sell as HOLD.
                 A project that stops trading before the exit is sold at its last close less 30% (sensitivities: 0% and 100% loss).
  Costs        : round trip 1.6% of the position (main), 0.8% and 2.4% as sensitivities. Net multiple = gross multiple x (1 - cost).
  Benchmark    : BTC bought at the same entry close and sold 365 days later, round trip cost 0.8% (the same BTC cost at every level).
                 Compared trade by trade (same dates): log(net multiple of the project) - log(net multiple of BTC).
  Variants     : 2 rules x 2 exits = 4 verdicts. Baselines and sensitivities are shown but are not verdicts.
  A rule+exit PASSES only if ALL hold (main costs unless stated):
                 1. Years: in at least 3 entry years with 10+ selected trades, the mean log net multiple of the selected trades is above the
                    baseline's for that year in all those years but at most one.
                 2. Excess over baseline: D = average over selected trades of (log net multiple - that year's baseline mean log net
                    multiple). One-sided p-value from 5,000 draws of random same-size subsets of the baseline inside each year
                    (seed 12345) is at most 0.01.
                 3. Against BTC: the average of log(net multiple / BTC net multiple) over the selected trades is above 0.
                 4. Not luck: after removing the 3 best selected trades, the average net multiple of the rest is at least 1.0 and the
                    average log excess against BTC of the rest is above 0.
                 5. Stress: with 2.4% costs and a 100% loss on projects that stop trading, conditions 2 and 3 still hold.
  Gate         : a PASS only makes the rule a candidate for the locked 2025-2026 test; it is not a live-trading signal.
  Before anything is final (open, not done here): re-check the halal screen of every token the rule buys; Kraken availability, fees and
                 order minimums; the traits' direction on data that was not used to find it (the locked data).
  Limits       : about 250 trades in all; four entry years; 2020 and 2021 dominate the winners; positions bought at the day-90 close
                 (a real buy happens a little later at a different price); sells at closes (fills in thin coins would be worse);
                 Binance-listed projects only; costs are a flat guess.

Usage
  python step8_rule_backtest.py
"""
import csv
import math
import os
import random
from bisect import bisect_left, bisect_right
from datetime import timedelta
from statistics import mean, median

import momentum_backtest as mb
import step7_yearly_traits as s7

PRICE_DIR = mb.PRICE_DIR
OUT_PATH = os.path.join("data", "step8_trades.csv")
NON_PROJECT = frozenset(["PAX", "USDS", "USDSB", "PAXG", "SUSD", "UST", "BETH", "WBTC", "WBETH", "BKRW", "BNSOL"])
RULES = (("A", "ret_7_90", "Return since day 7"), ("B", "vol_trend", "Volume trend (last 30 days vs days 1-30)"))
EXITS = ("HOLD", "TRAIL")
COST = 0.016
COST_LOW, COST_HIGH = 0.008, 0.024
BTC_COST = 0.008
DEAD_LOSS = 0.30
TRAIL = 0.35
HOLD_DAYS = 365
POOL_DAYS = 365
MIN_POOL = 15
MIN_YEAR_SEL = 10
N_PERM = 5000
SEED = 12345
P_MAX = 0.01
DROP_BEST = 3


def universe(rows):
    return [r for r in rows if r["liquid"] and r["symbol"][:-4] not in NON_PROJECT]


def select(rows, key):
    """[(row, selected)] for the rows eligible for the rule, using only liquid projects that entered in the 365 days before each one."""
    have = sorted((r for r in rows if r[key] is not None), key=lambda r: (r["entry"], r["symbol"]))
    out = []
    for r in have:
        pool = [x[key] for x in have if r["entry"] - timedelta(days=POOL_DAYS) <= x["entry"] < r["entry"]]
        if len(pool) < MIN_POOL:
            continue
        thr = sorted(pool)[math.ceil(len(pool) / 3) - 1]
        out.append((r, r[key] <= thr))
    return out


def gross_multiple(seg, exit_rule, dead_loss):
    """Gross multiple of one project bought at its day-90 close and exited by the rule."""
    o, c = seg["ords"], seg["close"]
    i = bisect_left(o, o[0] + s7.AGE)
    end = o[i] + HOLD_DAYS
    j = bisect_right(o, end) - 1
    dead = o[-1] < end
    if exit_rule == "TRAIL":
        high = c[i]
        for k in range(i + 1, j + 1):
            high = max(high, c[k])
            if c[k] <= (1 - TRAIL) * high:
                return c[k] / c[i]
    g = c[j] / c[i]
    return g * (1 - dead_loss) if dead else g


def btc_net(row, btc):
    bo, bc = btc
    e = row["entry"].toordinal()
    j = bisect_left(bo, e)
    if j >= len(bo) or bo[j] != e:
        return None
    k = bisect_right(bo, e + HOLD_DAYS) - 1
    if bo[k] < e + HOLD_DAYS - s7.TOL:
        return None
    return bc[k] / bc[j] * (1 - BTC_COST)


def trades(flagged, segs, btc, exit_rule, cost=COST, dead_loss=DEAD_LOSS):
    out = []
    for r, sel in flagged:
        b = btc_net(r, btc)
        if b is None:
            continue
        net = gross_multiple(segs[r["symbol"] + "#0"], exit_rule, dead_loss) * (1 - cost)
        out.append({"symbol": r["symbol"], "entry": r["entry"], "year": r["year"], "sel": sel, "net": net, "btc": b,
                    "ln": math.log(max(net, 1e-9)), "lx": math.log(max(net, 1e-9) / b)})
    return out


def excess_and_p(tr, n_perm=N_PERM, seed=SEED):
    """D (selected minus year baseline, mean log net multiple) and its one-sided shuffle p-value."""
    base = {}
    sel = {}
    for t in tr:
        base.setdefault(t["year"], []).append(t["ln"])
        if t["sel"]:
            sel.setdefault(t["year"], []).append(t["ln"])
    ns = sum(len(v) for v in sel.values())
    if ns == 0:
        return None, None
    d_obs = sum(sum(v) - len(v) * mean(base[y]) for y, v in sel.items()) / ns
    rng = random.Random(seed)
    ge = 0
    for _ in range(n_perm):
        d = sum(sum(rng.sample(base[y], len(v))) - len(v) * mean(base[y]) for y, v in sel.items()) / ns
        if d >= d_obs - 1e-12:
            ge += 1
    return d_obs, (ge + 1) / (n_perm + 1)


def judge(main, stress, n_perm=N_PERM, seed=SEED):
    """Verdict from the main-cost trades and the stress-cost trades (same selections)."""
    sel = [t for t in main if t["sel"]]
    res = {"n_sel": len(sel), "n_all": len(main), "verdict": "no", "conds": None}
    if not sel:
        return res
    by = {}
    for t in main:
        by.setdefault(t["year"], {"s": [], "a": []})["a"].append(t["ln"])
        if t["sel"]:
            by[t["year"]]["s"].append(t["ln"])
    q = {y: mean(v["s"]) > mean(v["a"]) for y, v in by.items() if len(v["s"]) >= MIN_YEAR_SEL}
    c1 = len(q) >= 3 and sum(1 for ok in q.values() if not ok) <= 1
    d, p = excess_and_p(main, n_perm, seed)
    c2 = p <= P_MAX and d > 0
    x = mean(t["lx"] for t in sel)
    c3 = x > 0
    rest = sorted(sel, key=lambda t: -t["net"])[DROP_BEST:]
    c4 = bool(rest) and mean(t["net"] for t in rest) >= 1.0 and mean(t["lx"] for t in rest) > 0
    sd, sp = excess_and_p(stress, n_perm, seed)
    ssel = [t for t in stress if t["sel"]]
    c5 = sp is not None and sp <= P_MAX and sd > 0 and mean(t["lx"] for t in ssel) > 0
    conds = (c1, c2, c3, c4, c5)
    res.update({"conds": conds, "years_ok": q, "d": d, "p": p, "x": x, "stress_p": sp, "stress_x": mean(t["lx"] for t in ssel) if ssel else None,
                "rest_mean": mean(t["net"] for t in rest) if rest else None, "rest_x": mean(t["lx"] for t in rest) if rest else None,
                "verdict": "PASS" if all(conds) else "no"})
    return res


def pc(v, d=0):
    return "n/a" if v is None else f"{v * 100:.{d}f}%"


def fx(v, d=2):
    return "n/a" if v is None else f"{v:.{d}f}x"


def sg(v, d=3):
    return "n/a" if v is None else f"{v:+.{d}f}"


def report(rows, segs, btc, n_perm=N_PERM, out_path=OUT_PATH):
    uni = universe(rows)
    print(f"\n## Step 8 - Rule backtest ({len(uni)} liquid projects after removing non-project tokens; entry at day {s7.AGE})")
    flagged = {key: select(uni, key) for _, key, _ in RULES}
    years = sorted({r["year"] for fl in flagged.values() for r, _ in fl})

    print("\n### Table 1 - Sample: eligible projects (the baseline) and selected projects by entry year")
    print("| Rule | " + " | ".join(f"{y} eligible / selected" for y in years) + " | Total eligible / selected |")
    print("|---|" + "---|" * (len(years) + 1))
    for name, key, label in RULES:
        fl = flagged[key]
        cells = [f"{sum(1 for r, s in fl if r['year'] == y)} / {sum(1 for r, s in fl if r['year'] == y and s)}" for y in years]
        print(f"| {name}: {label} | " + " | ".join(cells) + f" | {len(fl)} / {sum(1 for _, s in fl if s)} |")

    results, main_tr = {}, {}
    for name, key, label in RULES:
        for ex in EXITS:
            main_tr[(name, ex)] = trades(flagged[key], segs, btc, ex)
            stress = trades(flagged[key], segs, btc, ex, COST_HIGH, 1.0)
            results[(name, ex)] = judge(main_tr[(name, ex)], stress, n_perm)

    print("\n### Table 2 - Net multiple per trade by entry year at 1.6% costs (selected vs baseline = all eligible vs BTC over the same windows)")
    print("| Rule | Exit | Year | Selected | Mean net | Median net | 2x or more | Under 0.5x | Baseline mean | Baseline median | BTC mean (selected windows) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, key, label in RULES:
        for ex in EXITS:
            tr = main_tr[(name, ex)]
            for y in years + ["All"]:
                sub = [t for t in tr if y == "All" or t["year"] == y]
                s = [t for t in sub if t["sel"]]
                if not s:
                    print(f"| {name} | {ex} | {y} | 0 |" + " |" * 7)
                    continue
                print(f"| {name} | {ex} | {y} | {len(s)} | {fx(mean(t['net'] for t in s))} | {fx(median(t['net'] for t in s))} | "
                      f"{pc(sum(1 for t in s if t['net'] >= 2) / len(s))} | {pc(sum(1 for t in s if t['net'] < 0.5) / len(s))} | "
                      f"{fx(mean(t['net'] for t in sub))} | {fx(median(t['net'] for t in sub))} | {fx(mean(t['btc'] for t in s))} |")

    print("\n### Table 3 - Verdicts")
    print("| Rule | Exit | Selected | 1 Years | 2 D (log) | p | 3 vs BTC (log) | 4 Without best 3: mean net / vs BTC | 5 Stress p / vs BTC | Verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    yn = lambda b: "ok" if b else "FAIL"
    for name, key, label in RULES:
        for ex in EXITS:
            j = results[(name, ex)]
            if j["conds"] is None:
                print(f"| {name} | {ex} | 0 |" + " n/a |" * 7 + " no |")
                continue
            c = j["conds"]
            print(f"| {name} | {ex} | {j['n_sel']} of {j['n_all']} | {yn(c[0])} ({sum(1 for v in j['years_ok'].values() if v)} of {len(j['years_ok'])} years above) | "
                  f"{sg(j['d'])} | {j['p']:.4f} {yn(c[1])} | {sg(j['x'])} {yn(c[2])} | {fx(j['rest_mean'])} / {sg(j['rest_x'])} {yn(c[3])} | "
                  f"{j['stress_p']:.4f} / {sg(j['stress_x'])} {yn(c[4])} | {j['verdict']} |")

    print("\n### Table 4 - Sensitivities (information only): mean net multiple of the selected trades, and of the baseline in brackets")
    print("| Rule | Exit | Cost 0.8% | Cost 1.6% | Cost 2.4% | Dead coins: 0% loss | 30% loss | 100% loss |")
    print("|---|---|---|---|---|---|---|---|")
    for name, key, label in RULES:
        for ex in EXITS:
            cells = []
            for cost, dl in ((COST_LOW, DEAD_LOSS), (COST, DEAD_LOSS), (COST_HIGH, DEAD_LOSS), (COST, 0.0), (COST, DEAD_LOSS), (COST, 1.0)):
                tr = trades(flagged[key], segs, btc, ex, cost, dl)
                s = [t for t in tr if t["sel"]]
                cells.append(f"{fx(mean(t['net'] for t in s))} ({fx(mean(t['net'] for t in tr))})" if s else "n/a")
            print(f"| {name} | {ex} | " + " | ".join(cells) + " |")

    print("\n### Table 5 - Gate written before the run")
    passed = [f"{n}+{e}" for n, _, _ in RULES for e in EXITS if results[(n, e)]["verdict"] == "PASS"]
    print(f"- Rules passing: {', '.join(passed) or 'none'}")
    print("Gate: PASS - the passing rule(s) become candidates for the locked 2025-2026 test (not live trading)." if passed else
          "Gate: FAIL - no rule passes. The Step 7 traits do not give a tradable rule on this data.")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule", "exit", "symbol", "entry_date", "entry_year", "selected", "net_multiple_1.6pct", "btc_net_multiple"])
        for (name, ex), tr in sorted(main_tr.items()):
            for t in sorted(tr, key=lambda t: (t["entry"], t["symbol"])):
                w.writerow([name, ex, t["symbol"], t["entry"].isoformat(), t["year"], int(t["sel"]), f"{t['net']:.4f}", f"{t['btc']:.4f}"])
    print(f"\nEvery trade is saved in {out_path}.")
    return results


def main(price_dir=PRICE_DIR, out_path=OUT_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    if s7.BTC_ID not in segs:
        print("BTCUSDT is missing. Stopping.")
        return
    b = segs[s7.BTC_ID]
    report(s7.collect(segs), segs, (b["ords"], b["close"]), N_PERM, out_path)


if __name__ == "__main__":
    main()
