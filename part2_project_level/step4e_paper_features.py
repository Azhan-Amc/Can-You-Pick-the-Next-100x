"""
Step 4e - Do the traits suggested by the research papers predict which coins do better? One trait at a time. No strategy yet.

Papers behind the traits (abstracts checked 2026-10-12; full texts not read):
  Cakici, Shahzad, Bedowska-Sojka, Zaremba (2024, Int. Rev. Financial Analysis): price level, past alpha, illiquidity and momentum
      carry the predictability; returns come from the long leg; alphas are "concentrated in hard-to-trade assets".
  Jia, Liu, Yan (2021, Finance Research Letters), 84 coins, intraday data: volatility and kurtosis relate positively, skewness
      negatively, to future returns; the effect comes from extreme positive returns.
  Guo, Sang, Tu, Wang (2024, J. Economic Dynamics and Control): other coins' lagged returns predict a coin (long-short, model based).
      NOT tested here: it needs a multi-coin forecasting model and short positions.
  (Momentum and volatility were already tested in Steps 4a-4b without a signal.)

Reads data/prices/*.csv. No network. Entries 2020-01 to 2023-12 only. Writes data/step4e_obs.csv.

Fixed BEFORE looking at any result
  Snapshots   : the 1st of each month, 2020-01 to 2023-12 (48), close to close, as in Step 4a. Traits use data up to that close only.
  Universes   : BROAD = listed 90+ days and median traded value over the last 30 days of 100,000+ USDT/day (as in Step 4a).
                LIQUID = same but 1,000,000+ USDT/day (the tradable set used in Steps 3-4d). The papers' claim that the effect sits in
                hard-to-trade coins predicts it shows in BROAD and vanishes in LIQUID.
  Traits (6)  : price level (log10 of the close); illiquidity (average over 30 days of |daily log return| / traded value, log10);
                past alpha (90 days: mean daily log return minus beta x mean BTC daily log return, beta by least squares, at least 60
                matched days); skewness of 30 daily log returns; excess kurtosis of the same; largest daily return in 30 days.
                Daily data only, so skewness and kurtosis are daily proxies, not the papers' intraday measures.
  Outcomes    : (a) 30-day return: close 30 days later over the close at the snapshot, minus 1 (the papers' horizon).
                (b) 12-month multiple: close 365 days later over the close at the snapshot (our holding horizon).
                A coin that stops trading before the end is valued at its last close less 30% (as in Step 4c).
  Ranking     : each month, coins that have the trait are cut into 5 equal groups (Q1 lowest ... Q5 highest). Months with fewer than 25
                such coins are skipped.
  Statistics  : per month, spread = mean outcome of Q5 minus Q1. Over a period's months: t = mean / (standard deviation / sqrt(months)).
                Periods: A = snapshots 2020-2021, B = 2022-2023. The favourable (long) side is chosen from period A only: Q5 if A's mean
                spread is positive, else Q1. Long-leg excess = that group's monthly mean minus the month's mean over all coins with the trait.
  A trait PASSES for an outcome and a universe only if all hold:
                1. |t| of the spread is at least T in period A;
                2. the spread has the same sign in B and |t| is at least T;
                3. the long-leg excess is positive in A and has t of at least T in B.
                T = 2 for the 30-day outcome. T = 3 for the 12-month outcome, because its windows overlap (a year of monthly snapshots
                share the same future) and plain t-values are too generous.
  Gate        : a strategy test (Step 4f: long-only basket on the favourable side, costs, sleeves) is justified only if at least one
                trait passes in the LIQUID universe. If a trait passes only in BROAD, the papers' effect is real in this data but sits in
                coins we cannot trade, and Step 4e ends there.
  Variant count: 6 traits x 2 universes x 2 outcomes = 24 tests. At these thresholds a pass by luck is rare but not impossible.
  Limits      : daily candles; coins are only those on Binance; snapshot entry at the close, not the next open (a screen, not a trade);
                about four independent regimes; one test per trait, no combining of traits.

Usage
  python step4e_paper_features.py
"""
import csv
import math
import os
from bisect import bisect_left, bisect_right
from datetime import date
from statistics import median, mean, pstdev

import momentum_backtest as mb

PRICE_DIR = mb.PRICE_DIR
OBS_PATH = os.path.join("data", "step4e_obs.csv")
BTC_ID = "BTCUSDT#0"
MIN_AGE = 90
UNIVERSES = (("BROAD", 100_000), ("LIQUID", 1_000_000))
HAIRCUT = 0.30
SPLIT = date(2022, 1, 1).toordinal()
MIN_COINS = 25
N_GROUPS = 5
T_MIN = {"r30": 2.0, "m12": 3.0}
TRAITS = [("log_price", "Price level (log10 of the close)"),
          ("illiq", "Illiquidity (log10 of average |daily return| / traded value)"),
          ("alpha_90", "Past alpha vs BTC (90 days)"),
          ("skew_30", "Skewness of 30 daily returns"),
          ("kurt_30", "Excess kurtosis of 30 daily returns"),
          ("max_30", "Largest daily return in 30 days")]
KEYS = [k for k, _ in TRAITS]
OUTCOMES = (("r30", "30-day return"), ("m12", "12-month multiple"))


def snapshots():
    return [date(y, m, 1).toordinal() for y in range(2020, 2024) for m in range(1, 13)]


def traits(seg, i, btc):
    """The six traits at index i, or None for the ones that lack history. btc = {ordinal: close}."""
    o, c, q = seg["ords"], seg["close"], seg["qv"]
    out = {k: None for k in KEYS}
    out["log_price"] = math.log10(c[i])
    pairs = [k for k in range(max(1, i - 29), i + 1) if o[k] - o[k - 1] == 1]
    if len(pairs) >= 20:
        lr = [math.log(c[k] / c[k - 1]) for k in pairs]
        am = [abs(math.log(c[k] / c[k - 1])) / q[k] for k in pairs if q[k] > 0]
        if am and sum(am) > 0:
            out["illiq"] = math.log10(sum(am) / len(am) * 1e6)
        n = len(lr)
        mu = sum(lr) / n
        m2 = sum((x - mu) ** 2 for x in lr) / n
        if m2 > 0:
            out["skew_30"] = (sum((x - mu) ** 3 for x in lr) / n) / m2 ** 1.5
            out["kurt_30"] = (sum((x - mu) ** 4 for x in lr) / n) / m2 ** 2 - 3.0
        out["max_30"] = max(c[k] / c[k - 1] - 1 for k in pairs)
    xs, ys = [], []
    for k in range(max(1, i - 89), i + 1):
        if o[k] - o[k - 1] == 1 and o[k] in btc and o[k] - 1 in btc:
            xs.append(math.log(btc[o[k]] / btc[o[k] - 1]))
            ys.append(math.log(c[k] / c[k - 1]))
    if len(xs) >= 60:
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        vx = sum((x - mx) ** 2 for x in xs)
        if vx > 0:
            beta = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx
            out["alpha_90"] = my - beta * mx
    return out


def outcome(seg, i, s, days):
    """Close `days` days after the snapshot over the snapshot close; a coin that stopped trading before then: last close less 30%."""
    o, c = seg["ords"], seg["close"]
    e = s + days
    if o[-1] < e:
        return c[-1] / c[i] * (1 - HAIRCUT)
    j = bisect_right(o, e) - 1
    return c[j] / c[i]


def collect(segs):
    btc = {o: v for o, v in zip(segs[BTC_ID]["ords"], segs[BTC_ID]["close"])}
    rows = []
    for sid, seg in segs.items():
        o, q = seg["ords"], seg["qv"]
        for s in snapshots():
            i = bisect_left(o, s)
            if i >= len(o) or o[i] != s or s - o[0] < MIN_AGE:
                continue
            vol = median(q[max(0, i - 29): i + 1])
            if vol < UNIVERSES[0][1]:
                continue
            row = {"snap": s, "symbol": seg["symbol"], "segment": sid, "vol": vol,
                   "r30": outcome(seg, i, s, 30) - 1.0, "m12": outcome(seg, i, s, 365)}
            row.update(traits(seg, i, btc))
            rows.append(row)
    return rows


def tstat(xs):
    if len(xs) < 12:
        return None
    sd = pstdev(xs) * math.sqrt(len(xs) / (len(xs) - 1))
    return mean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else None


def monthly(rows, trait, outcome_key):
    """{snapshot: (Q1 mean, Q5 mean, all mean)} for months with enough coins that have the trait."""
    by = {}
    for r in rows:
        if r[trait] is not None:
            by.setdefault(r["snap"], []).append(r)
    out = {}
    for s, rs in by.items():
        if len(rs) < MIN_COINS:
            continue
        rs = sorted(rs, key=lambda r: (r[trait], r["segment"]))
        n = len(rs)
        groups = [[] for _ in range(N_GROUPS)]
        for pos, r in enumerate(rs):
            groups[min(N_GROUPS - 1, pos * N_GROUPS // n)].append(r[outcome_key])
        out[s] = [mean(g) for g in groups] + [mean(r[outcome_key] for r in rs)]
    return out


def judge(rows, trait, okey):
    """Returns a dict with the numbers for the table and the verdict."""
    mo = monthly(rows, trait, okey)
    a = [v for s, v in sorted(mo.items()) if s < SPLIT]
    b = [v for s, v in sorted(mo.items()) if s >= SPLIT]
    T = T_MIN[okey]
    res = {"na": len(a), "nb": len(b), "verdict": "not enough months"}
    if len(a) < 12 or len(b) < 12:
        return res
    spread = lambda v: v[N_GROUPS - 1] - v[0]
    sa, sb = [spread(v) for v in a], [spread(v) for v in b]
    ta, tb = tstat(sa), tstat(sb)
    side = N_GROUPS - 1 if mean(sa) > 0 else 0
    la = [v[side] - v[N_GROUPS] for v in a]
    lb = [v[side] - v[N_GROUPS] for v in b]
    tlb = tstat(lb)
    res.update({"spread_a": mean(sa), "t_a": ta, "spread_b": mean(sb), "t_b": tb, "side": "Q5" if side else "Q1",
                "lead_a": mean(la), "lead_b": mean(lb), "t_lb": tlb})
    ok1 = ta is not None and abs(ta) >= T
    ok2 = tb is not None and mean(sa) * mean(sb) > 0 and abs(tb) >= T
    ok3 = mean(la) > 0 and tlb is not None and tlb >= T
    res["conds"] = (ok1, ok2, ok3)
    res["verdict"] = "PASS" if (ok1 and ok2 and ok3) else "no"
    return res


def fmt(x, d=3):
    return "n/a" if x is None else f"{x:+.{d}f}"


def report(rows, obs_path=OBS_PATH):
    print(f"\n## Step 4e - Traits from the research papers, one at a time ({len(rows)} coin-months in the broad universe, snapshots 2020-01 to 2023-12)")
    uni = {name: [r for r in rows if r["vol"] >= thr] for name, thr in UNIVERSES}
    print("\n### Table 1 - Sample")
    print("| Universe | Coin-months | Coins | Months used (A / B) for the 30-day outcome |")
    print("|---|---|---|---|")
    for name, _ in UNIVERSES:
        j = judge(uni[name], "log_price", "r30")
        print(f"| {name} | {len(uni[name])} | {len({r['symbol'] for r in uni[name]})} | {j['na']} / {j['nb']} |")

    results = {}
    for okey, olabel in OUTCOMES:
        print(f"\n### Table 2{'a' if okey == 'r30' else 'b'} - Outcome: {olabel}. Spread = Q5 minus Q1 (monthly average, t-value), long leg = favourable side chosen from period A")
        print("Period A = snapshots 2020-2021, B = 2022-2023. Excess = long-leg group minus all coins that month.")
        print("| Trait | Universe | Spread A (t) | Spread B (t) | Long side | Excess A | Excess B (t) | Needed t | Verdict |")
        print("|---|---|---|---|---|---|---|---|---|")
        for key, label in TRAITS:
            for name, _ in UNIVERSES:
                j = judge(uni[name], key, okey)
                results[(key, name, okey)] = j
                if "spread_a" not in j:
                    print(f"| {label} | {name} | n/a | n/a | n/a | n/a | n/a | {T_MIN[okey]:g} | {j['verdict']} |")
                    continue
                print(f"| {label} | {name} | {fmt(j['spread_a'])} ({fmt(j['t_a'], 1)}) | {fmt(j['spread_b'])} ({fmt(j['t_b'], 1)}) | {j['side']} | "
                      f"{fmt(j['lead_a'])} | {fmt(j['lead_b'])} ({fmt(j['t_lb'], 1)}) | {T_MIN[okey]:g} | {j['verdict']} |")

    print("\n### Table 3 - Average outcome by group, LIQUID universe, all months pooled (for a feel of the shape, not a test)")
    print("| Trait | Outcome | Q1 | Q2 | Q3 | Q4 | Q5 |")
    print("|---|---|---|---|---|---|---|")
    for key, label in TRAITS:
        for okey, olabel in OUTCOMES:
            mo = monthly(uni["LIQUID"], key, okey)
            if not mo:
                print(f"| {label} | {olabel} | n/a | n/a | n/a | n/a | n/a |")
                continue
            vals = [mean(v[g] for v in mo.values()) for g in range(N_GROUPS)]
            print(f"| {label} | {olabel} | " + " | ".join(f"{x:+.3f}" if okey == "r30" else f"{x:.2f}x" for x in vals) + " |")

    print("\n### Table 4 - Gate written before the run")
    passed_liquid = [(k, o) for k in KEYS for o, _ in OUTCOMES if results[(k, "LIQUID", o)]["verdict"] == "PASS"]
    passed_broad = [(k, o) for k in KEYS for o, _ in OUTCOMES if results[(k, "BROAD", o)]["verdict"] == "PASS"]
    print(f"- Traits passing in the BROAD universe: {', '.join(f'{k} ({o})' for k, o in passed_broad) or 'none'}")
    print(f"- Traits passing in the LIQUID universe: {', '.join(f'{k} ({o})' for k, o in passed_liquid) or 'none'}")
    if passed_liquid:
        print("Gate: PASS - a strategy test (Step 4f) is justified for the traits above.")
    elif passed_broad:
        print("Gate: FAIL - the effect shows only in coins we cannot trade. Step 4e ends here.")
    else:
        print("Gate: FAIL - no trait passes anywhere. Step 4e ends here.")

    os.makedirs(os.path.dirname(obs_path) or ".", exist_ok=True)
    with open(obs_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["snapshot", "symbol", "median_30d_value"] + KEYS + ["r30", "m12"])
        for r in sorted(rows, key=lambda r: (r["snap"], r["symbol"])):
            w.writerow([date.fromordinal(r["snap"]).isoformat(), r["symbol"], f"{r['vol']:.0f}"] +
                       ["" if r[k] is None else f"{r[k]:.6g}" for k in KEYS] + [f"{r['r30']:.6g}", f"{r['m12']:.6g}"])
    print(f"\nEvery coin-month is saved in {obs_path}.")
    return results


def main(price_dir=PRICE_DIR):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    if BTC_ID not in segs:
        print("BTCUSDT is missing. Stopping.")
        return
    report(collect(segs))


if __name__ == "__main__":
    main()
