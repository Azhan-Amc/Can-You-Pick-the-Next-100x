"""
Step 4c - Buy every eligible coin, sell each one when it has a big pump. NO prediction, no selection.

Question: if every month you bought all liquid coins and sold each one after it closed at 3x / 5x / 10x its
purchase price (or after 12 months if it never did), would that beat just holding them 12 months, or BTC?

Reads data/prices/*.csv. No network. Entries 2020-01 to 2023-12 only, so every 12-month window ends by 2024-12-31.
The locked final test (2025-01 onward) is never loaded: the script refuses to run if it sees it.

Fixed BEFORE looking at any result
  Universe on an entry day : a coin (series piece, same cutting rule as Step 2b) that is listed 60+ days and whose median
                             traded value over the last 30 days is 1,000,000+ USDT/day, using data up to the day before.
                             Same universe as the Step 3 basket. Brand-new launches (Pump.fun style) cannot qualify: they have
                             no Binance USDT history of 60 days. Memes are kept, and a no-memes run is shown (list in Step 3).
  Entry                    : the OPEN of the 1st of each month, equal weight across all eligible coins.
  Overlap                  : 12 sleeves, each 1/12 of the account. Sleeve k buys in calendar month k of 2020, holds 12 months,
                             then re-buys with everything it has (compounding). Before its first buy a sleeve is cash.
                             After 2023 no new buys are made (the windows would reach into the locked period), so the account
                             drifts into cash during 2024. The same coin held by several sleeves is added exposure, not netted.
  Target trigger           : a position is sold when a DAILY CLOSE is at least 3x / 5x / 10x its entry price.
                             Fill = the OPEN of the next day (can be above or below the target). Intraday wicks that do not
                             close there are ignored (conservative; intraday spikes are a separate study).
                             Sale cash stays idle (0% interest) until the sleeve's next buy. A coin is never re-bought inside a cohort.
  No target (baseline)     : the same sleeves hold everything until the same date 12 months later and re-buy.
  Expiry                   : positions without a hit are sold at the open of the sleeve's next entry date.
  Stopped coins            : if a coin's data ends (or has a gap of more than 5 days) before it can be sold, it is sold at its
                             last close less a haircut. The last price is NOT assumed sellable: base haircut 30% (an assumption,
                             not data), bounds shown at 0% and 100% (total loss).
  Costs (round trip)       : 0.8% = maker fees both ways, perfect limit fills, no slippage (best case).
                             1.6% = taker fees both ways, or maker fees plus 0.8% slippage.
                             2.4% = taker fees plus about 0.8% slippage/spread (thinner coins).
                             Charged per side (half each) on every buy and every sell. Account values are liquidation values
                             (net of the exit fee), which is conservative.
  Regime                   : BTC close the day before entry above (or not) its 200-day average, from BTC data only.
  Capacity                 : the account size at which the smallest position would be 1% of that coin's 30-day median daily
                             volume is printed.
  Extra checks (the only ones): dead-coin haircut 0% / 30% / 100%; no memes; 20 random coins per cohort (100 runs, seed 12345),
                             because holding 200+ coins is not practical on a small account.
  Pass test (all must hold, at 1.6% unless stated) for a target to count:
     1. final account beats the same-sleeve hold-12-months baseline, over the full period AND over 2020-12 to 2023-12
        (the window where every sleeve is invested);
     2. final account is above 1.0x at 2.4%;
     3. still beats the hold baseline when every stopped coin is a total loss;
     4. the 20-coin median beats 1.0x and beats the 20-coin median of the hold baseline;
     5. final account beats BTC held on the same sleeves.
  Variant count            : 4 exits x 3 costs, plus 3 haircuts, plus no-memes, plus 20-coin runs. Nothing else is tried.
  Data limits              : Binance-listed coins only (Kraken lists far fewer; Kraken listing history is not in the data, so this
                             is an upper bound for a Kraken-only trader). Daily candles: no intraday path, no order book.
                             The halal screen of tokens is not applied and would shrink the universe. Entry cohorts overlap in time,
                             so noise ranges are understated. 2020-2021 was an exceptional period for altcoins.

Usage
  python step4c_target_exit.py
"""
import csv
import os
import random
from datetime import date
from statistics import median

import momentum_backtest as mb

PRICE_DIR = mb.PRICE_DIR
POS_PATH = os.path.join("data", "step4c_positions.csv")
START, END = mb.START, mb.END
MIN_AGE, MIN_VOL = mb.MIN_AGE, mb.MIN_VOL
TARGETS = (3.0, 5.0, 10.0, None)
NAMES = ("3x target", "5x target", "10x target", "No target (hold 12 months)")
COSTS = mb.COSTS
MID = 1                      # index of the 1.6% cost level
HAIRCUT = 0.30
HAIRCUTS = (0.0, 0.30, 1.0)
GAP_TOL = 5
REGIME_DAYS = 200
N_SLEEVES = 12
SUBSET = 20
N_RUNS = 100
SEED = 12345
W_LO = date(2020, 12, 1).toordinal() - START      # first day when every sleeve is invested
W_HI = date(2023, 12, 31).toordinal() - START     # last day before the first sleeve finishes its last cohort
BTC_ID = "BTCUSDT#0"


# ---------------------------------------------------------------- building blocks
def eligible(segs, d):
    out = []
    for sid, s in segs.items():
        k, kp = s["idx"].get(d), s["idx"].get(d - 1)
        if k is not None and kp is not None and d - 1 - s["ords"][0] >= MIN_AGE and s["vol30"][kp] >= MIN_VOL:
            out.append(sid)
    return sorted(out)


def regime(btc, d):
    k = btc["idx"].get(d - 1)
    if k is None or k < REGIME_DAYS - 1:
        return None
    avg = sum(btc["close"][k - REGIME_DAYS + 1: k + 1]) / REGIME_DAYS
    return "above" if btc["close"][k] > avg else "below"


def outcomes_for(seg, d, E):
    """Path of price/entry for each day of the cohort, and what happens under each exit rule.
    Per rule: (kind, raw exit multiple, last day index the position is still open, first day index it is cash or None)."""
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
    outs = []
    for T in TARGETS:
        hit = None
        if T is not None:
            for j in data_days:
                if R[j] >= T:
                    hit = j
                    break
        if hit is not None:
            kk = ks[hit] + 1
            if kk < n and o[kk] == o[ks[hit]] + 1:
                jn = o[kk] - d
                outs.append(("hit", op[kk] / entry, hit, jn if jn < L else None))
            else:
                outs.append(("stopped", R[hit], hit - 1, hit))
        elif m_exp is not None:
            outs.append(("expiry", m_exp, L - 1, None))
        else:
            outs.append(("stopped", R[last_j], last_j - 1, last_j))
    return R, outs


def new_acc(L):
    return {"open": [0.0] * L, "dreg": [0.0] * (L + 1), "ddel": [0.0] * (L + 1), "reg": 0.0, "del": 0.0, "n": 0}


def add_to_acc(acc, R, out):
    kind, m, open_end, closed_from = out
    acc["n"] += 1
    for j in range(open_end + 1):
        acc["open"][j] += R[j]
    if closed_from is not None:
        acc["ddel" if kind == "stopped" else "dreg"][closed_from] += m
    acc["del" if kind == "stopped" else "reg"] += m


def finish_acc(acc, L):
    n = acc["n"]
    if n == 0:
        return None
    reg, dele, r, dl = [0.0] * L, [0.0] * L, 0.0, 0.0
    for j in range(L):
        r += acc["dreg"][j]
        dl += acc["ddel"][j]
        reg[j], dele[j] = r / n, dl / n
    return {"open": [v / n for v in acc["open"]], "reg": reg, "del": dele,
            "reg_sum": acc["reg"] / n, "del_sum": acc["del"] / n, "n": n}


def build_cohorts(segs):
    btc = segs[BTC_ID]
    cohorts = []
    for y in range(2020, 2024):
        for m in range(1, 13):
            d, E = date(y, m, 1).toordinal(), date(y + 1, m, 1).toordinal()
            L = E - d
            members = eligible(segs, d)
            accs = {name: [new_acc(L) for _ in TARGETS] for name in ("all", "nomeme", "btc")}
            positions = []
            for sid in members:
                R, outs = outcomes_for(segs[sid], d, E)
                meme = segs[sid]["symbol"][:-4] in mb.MEME_BASES
                targets_sets = ["all"] + ([] if meme else ["nomeme"]) + (["btc"] if sid == BTC_ID else [])
                for name in targets_sets:
                    for ti, out in enumerate(outs):
                        add_to_acc(accs[name][ti], R, out)
                positions.append({"sid": sid, "symbol": segs[sid]["symbol"], "meme": meme,
                                  "kind": [o[0] for o in outs], "m": [o[1] for o in outs],
                                  "vol30": segs[sid]["vol30"][segs[sid]["idx"][d - 1]]})
            cohorts.append({"d": d, "E": E, "L": L, "sleeve": m - 1, "year": y, "month": m, "regime": regime(btc, d),
                            "members": set(members), "positions": positions,
                            "sets": {name: [finish_acc(a, L) for a in lst] for name, lst in accs.items()}})
    return cohorts


# ---------------------------------------------------------------- account simulation
def account(cohorts, setname, ti, cs, h):
    """Daily account value (liquidation value), START to END, for one exit rule, cost per side cs, haircut h."""
    days = END - START + 1
    series = [0.0] * days
    k = (1 - cs) ** 2
    for s in range(N_SLEEVES):
        v, pos = 1.0 / N_SLEEVES, 0
        for c in sorted((c for c in cohorts if c["sleeve"] == s), key=lambda c: c["d"]):
            j0 = c["d"] - START
            for t in range(pos, j0):
                series[t] += v
            a = c["sets"][setname][ti]
            if a is None:
                for t in range(j0, j0 + c["L"]):
                    series[t] += v
            else:
                for j in range(c["L"]):
                    series[j0 + j] += v * k * (a["open"][j] + a["reg"][j] + (1 - h) * a["del"][j])
                v *= k * (a["reg_sum"] + (1 - h) * a["del_sum"])
            pos = j0 + c["L"]
        for t in range(pos, days):
            series[t] += v
    return series


def eff(kind, m, h):
    return m * (1 - h) if kind == "stopped" else m


def subset_final(cohorts, cs, h, rng):
    """Final account when each cohort holds SUBSET random coins. Returns one value per exit rule."""
    k = (1 - cs) ** 2
    sleeves = [[1.0 / N_SLEEVES] * len(TARGETS) for _ in range(N_SLEEVES)]
    for c in sorted(cohorts, key=lambda c: c["d"]):
        pos = c["positions"]
        if not pos:
            continue
        pick = pos if len(pos) <= SUBSET else [pos[i] for i in rng.sample(range(len(pos)), SUBSET)]
        for ti in range(len(TARGETS)):
            f = k * sum(eff(p["kind"][ti], p["m"][ti], h) for p in pick) / len(pick)
            sleeves[c["sleeve"]][ti] *= f
    return [sum(s[ti] for s in sleeves) for ti in range(len(TARGETS))]


def dd_stats(series, lo=0, hi=None):
    """Worst drop and longest time below a previous peak, within series[lo:hi+1]."""
    hi = len(series) - 1 if hi is None else hi
    peak = series[lo - 1] if lo > 0 else 1.0
    worst, run, longest = 0.0, 0, 0
    for v in series[lo: hi + 1]:
        if v >= peak:
            peak, run = v, 0
        else:
            run += 1
            longest = max(longest, run)
            worst = min(worst, v / peak - 1)
    return worst, longest


def window_return(series):
    return series[W_HI] / series[W_LO - 1] - 1


def year_returns(series):
    out, prev = {}, 1.0
    for y in range(2020, 2025):
        v = series[date(y, 12, 31).toordinal() - START]
        out[y] = v / prev - 1
        prev = v
    return out


# ---------------------------------------------------------------- position statistics
def position_stats(cohorts, ti, cs, h):
    pos = [(c, p) for c in cohorts for p in c["positions"]]
    if not pos:
        return None
    k = (1 - cs) ** 2
    net = [eff(p["kind"][ti], p["m"][ti], h) * k for _, p in pos]
    by_cohort = []
    for c in cohorts:
        if c["positions"]:
            by_cohort.append(sum(eff(p["kind"][ti], p["m"][ti], h) * k for p in c["positions"]) / len(c["positions"]))
    return {"n": len(net), "hit": sum(1 for _, p in pos if p["kind"][ti] == "hit") / len(net),
            "stopped": sum(1 for _, p in pos if p["kind"][ti] == "stopped") / len(net),
            "mean": sum(net) / len(net), "median": median(net), "cohort_mean": sum(by_cohort) / len(by_cohort),
            "below1": sum(1 for x in net if x < 1) / len(net), "lost80": sum(1 for x in net if x <= 0.2) / len(net)}


def repeated_exposure(cohorts):
    """Average number of sleeves (including this one) holding the same coin at a buy, for buys when all sleeves are active."""
    ordered = sorted(cohorts, key=lambda c: c["d"])
    vals = []
    for i, c in enumerate(ordered):
        if c["d"] < W_LO + START:
            continue
        window = ordered[max(0, i - N_SLEEVES + 1): i + 1]
        for p in c["positions"]:
            vals.append(sum(1 for w in window if p["sid"] in w["members"]))
    return sum(vals) / len(vals) if vals else None


def capacity(cohorts):
    """Account size (USDT) at which the smallest position is 1% of that coin's 30-day median daily volume."""
    sizes = []
    for c in cohorts:
        n = len(c["positions"])
        for p in c["positions"]:
            sizes.append(0.01 * p["vol30"] * n * N_SLEEVES)
    sizes.sort()
    return (sizes[0], sizes[len(sizes) // 20]) if sizes else (None, None)


# ---------------------------------------------------------------- report
def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def mult(x):
    return "n/a" if x is None else f"{x:.2f}x"


def report(segs, n_runs=N_RUNS, pos_path=POS_PATH):
    cohorts = build_cohorts(segs)
    cs_list = [c / 2 for c in COSTS]
    npos = sum(len(c["positions"]) for c in cohorts)
    sizes = [len(c["positions"]) for c in cohorts]
    print(f"\n## Step 4c - Buy everything, sell at a target ({len(cohorts)} monthly cohorts, {npos} positions, entries 2020-01 to 2023-12)")
    rep = repeated_exposure(cohorts)
    cap_min, cap_p5 = capacity(cohorts)
    print(f"Coins per cohort: smallest {min(sizes)}, median {int(median(sizes))}, largest {max(sizes)}. "
          f"Average number of sleeves holding the same coin at a buy: {rep:.1f}." if rep else "")
    if cap_min:
        print(f"Capacity: the smallest position would be 1% of its coin's daily volume at an account of about "
              f"{cap_min / 1e6:.1f}M USDT (5th percentile of positions: {cap_p5 / 1e6:.1f}M). Volume is not the limit for a small account; "
              f"order minimums and the number of coins are.")

    series = {}
    for ti in range(len(TARGETS)):
        for ci, cs in enumerate(cs_list):
            series[("all", ti, ci, HAIRCUT)] = account(cohorts, "all", ti, cs, HAIRCUT)
    btc_series = {ci: account(cohorts, "btc", 3, cs, HAIRCUT) for ci, cs in enumerate(cs_list)}
    ref_basket = {ci: mb.basket_equity(segs, cs) for ci, cs in enumerate(cs_list)}
    btc_trade = [(BTC_ID, START, END, "close")]
    ref_btc = {ci: mb.run_equity(btc_trade, segs, cs, slots=1) for ci, cs in enumerate(cs_list)}

    def row(label, ci, s):
        dd, uw = dd_stats(s)
        wdd, wuw = dd_stats(s, W_LO, W_HI)
        return (f"| {label} | {pct(COSTS[ci])} | {mult(s[-1])} | {pct(dd)} | {uw} | {pct(window_return(s))} | {pct(wdd)} | {wuw} |")

    print("\n### Table 1 - Compounded account (all eligible coins, dead coins sold at last close less 30%)")
    print("Full period = 2020-01-01 to 2024-12-31, including the cash ramp-up in 2020 and the drift into cash in 2024. "
          "Window = 2020-12 to 2023-12, when every sleeve is invested. Time underwater = longest run of days below a previous peak.")
    print("| Exit rule | Round-trip cost | Final account | Worst drop | Days underwater | Window return | Window worst drop | Window days underwater |")
    print("|---|---|---|---|---|---|---|---|")
    for ti in range(len(TARGETS)):
        for ci in range(len(COSTS)):
            print(row(NAMES[ti], ci, series[("all", ti, ci, HAIRCUT)]))
    for ci in range(len(COSTS)):
        print(row("BTC only, same sleeves", ci, btc_series[ci]))
    for ci in range(len(COSTS)):
        print(row("Reference: Step 3 basket (monthly rebalance, always invested)", ci, ref_basket[ci]))
    for ci in range(len(COSTS)):
        print(row("Reference: BTC buy and hold (always invested)", ci, ref_btc[ci]))

    print("\n### Table 2 - Position outcomes at 1.6% round trip (every position of every cohort, equal weight)")
    print("| Exit rule | Positions | Reached target (sold on the hit) | Stopped trading | Mean multiple | Median multiple | Average cohort multiple | Below 1x | Lost 80% or more |")
    print("|---|---|---|---|---|---|---|---|---|")
    for ti in range(len(TARGETS)):
        s = position_stats(cohorts, ti, cs_list[MID], HAIRCUT)
        print(f"| {NAMES[ti]} | {s['n']} | {pct(s['hit']) if TARGETS[ti] else 'n/a'} | {pct(s['stopped'])} | {mult(s['mean'])} | "
              f"{mult(s['median'])} | {mult(s['cohort_mean'])} | {pct(s['below1'])} | {pct(s['lost80'])} |")

    print("\n### Table 3 - By entry year (1.6% round trip): average cohort multiple / share that reached the target")
    print("| Exit rule | 2020 | 2021 | 2022 | 2023 |")
    print("|---|---|---|---|---|")
    for ti in range(len(TARGETS)):
        cells = []
        for y in range(2020, 2024):
            s = position_stats([c for c in cohorts if c["year"] == y], ti, cs_list[MID], HAIRCUT)
            cells.append("n/a" if s is None else f"{mult(s['cohort_mean'])} / {pct(s['hit']) if TARGETS[ti] else 'n/a'}")
        print(f"| {NAMES[ti]} | " + " | ".join(cells) + " |")

    print("\n### Table 4 - By market regime at entry (BTC vs its 200-day average, 1.6% round trip)")
    print("| Exit rule | Regime | Cohorts | Average cohort multiple | Reached target | Below 1x |")
    print("|---|---|---|---|---|---|")
    for ti in range(len(TARGETS)):
        for reg in ("above", "below"):
            sub = [c for c in cohorts if c["regime"] == reg]
            s = position_stats(sub, ti, cs_list[MID], HAIRCUT)
            if s:
                print(f"| {NAMES[ti]} | BTC {reg} | {len(sub)} | {mult(s['cohort_mean'])} | {pct(s['hit']) if TARGETS[ti] else 'n/a'} | {pct(s['below1'])} |")

    print("\n### Table 5 - Account return by calendar year (1.6% round trip; 2020 includes the ramp-up, 2024 the drift into cash)")
    print("| Exit rule | 2020 | 2021 | 2022 | 2023 | 2024 |")
    print("|---|---|---|---|---|---|")
    rows = [(NAMES[ti], series[("all", ti, MID, HAIRCUT)]) for ti in range(len(TARGETS))]
    rows += [("BTC only, same sleeves", btc_series[MID]), ("Reference: Step 3 basket", ref_basket[MID]), ("Reference: BTC buy and hold", ref_btc[MID])]
    for label, s in rows:
        yr = year_returns(s)
        print(f"| {label} | " + " | ".join(pct(yr[y]) for y in range(2020, 2025)) + " |")

    print("\n### Table 6 - Sensitivity at 1.6% round trip: final account")
    print("| Exit rule | Dead coins sold at last close | Dead coins at last close less 30% | Dead coins a total loss | Without memes (30%) |")
    print("|---|---|---|---|---|")
    sens = {}
    for ti in range(len(TARGETS)):
        vals = []
        for h in HAIRCUTS:
            sv = series[("all", ti, MID, h)] if h == HAIRCUT else account(cohorts, "all", ti, cs_list[MID], h)
            sens[(ti, h)] = sv
            vals.append(sv[-1])
        nm = account(cohorts, "nomeme", ti, cs_list[MID], HAIRCUT)
        print(f"| {NAMES[ti]} | {mult(vals[0])} | {mult(vals[1])} | {mult(vals[2])} | {mult(nm[-1])} |")

    print(f"\n### Table 7 - Practical size: {SUBSET} random coins per cohort ({n_runs} runs, seed {SEED}), final account")
    print("| Exit rule | Round-trip cost | Median | 5th to 95th percentile | Runs above 1.0x |")
    print("|---|---|---|---|---|")
    sub_med = {}
    for ci, cs in enumerate(cs_list):
        runs = [subset_final(cohorts, cs, HAIRCUT, random.Random(SEED + r)) for r in range(n_runs)]
        for ti in range(len(TARGETS)):
            vals = sorted(r[ti] for r in runs)
            sub_med[(ti, ci)] = median(vals)
            print(f"| {NAMES[ti]} | {pct(COSTS[ci])} | {mult(median(vals))} | {mult(vals[int(0.05 * (len(vals) - 1))])} to "
                  f"{mult(vals[int(0.95 * (len(vals) - 1))])} | {pct(sum(1 for v in vals if v > 1) / len(vals), 0)} |")

    print("\n### Table 8 - Pass test written before the run (a target counts only if every line is yes)")
    print("| Exit rule | 1. Beats hold 12 months (full period and window) | 2. Above 1.0x at 2.4% | 3. Beats hold if dead coins are a total loss | "
          "4. 20-coin median above 1.0x and above hold's | 5. Beats BTC on the same sleeves | Verdict |")
    print("|---|---|---|---|---|---|---|")
    hold = 3
    for ti in range(3):
        s16 = series[("all", ti, MID, HAIRCUT)]
        h16 = series[("all", hold, MID, HAIRCUT)]
        c1 = s16[-1] > h16[-1] and window_return(s16) > window_return(h16)
        c2 = series[("all", ti, 2, HAIRCUT)][-1] > 1.0
        c3 = sens[(ti, 1.0)][-1] > sens[(hold, 1.0)][-1]
        c4 = sub_med[(ti, MID)] > 1.0 and sub_med[(ti, MID)] > sub_med[(hold, MID)]
        c5 = s16[-1] > btc_series[MID][-1]
        yn = lambda b: "yes" if b else "no"
        print(f"| {NAMES[ti]} | {yn(c1)} | {yn(c2)} | {yn(c3)} | {yn(c4)} | {yn(c5)} | {'PASS' if all((c1, c2, c3, c4, c5)) else 'FAIL'} |")
    print("\nReading: a PASS would describe 2020-2024 on Binance-listed coins. It is not yet a tested trading plan: "
          "Kraken availability, order minimums, the halal screen and the locked 2025-2026 test all remain.")

    os.makedirs(os.path.dirname(pos_path) or ".", exist_ok=True)
    with open(pos_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["entry_date", "symbol", "regime"] + [f"{n}_{x}" for n in ("3x", "5x", "10x", "hold") for x in ("kind", "raw_multiple")])
        for c in cohorts:
            for p in c["positions"]:
                row_ = [date.fromordinal(c["d"]).isoformat(), p["symbol"], c["regime"] or ""]
                for ti in range(len(TARGETS)):
                    row_ += [p["kind"][ti], f"{p['m'][ti]:.6g}"]
                w.writerow(row_)
    print(f"\nEvery position of every cohort is saved in {pos_path}.")
    return cohorts


def main(price_dir=PRICE_DIR, n_runs=N_RUNS, pos_path=POS_PATH):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = mb.load_universe(price_dir)
    b = segs.get(BTC_ID)
    if b is None or b["ords"][0] > START - REGIME_DAYS - 1 or b["ords"][-1] < END:
        print("BTCUSDT must cover 2019-06 to 2024-12-31 without a cut. Stopping.")
        return
    report(segs, n_runs=n_runs, pos_path=pos_path)


if __name__ == "__main__":
    main()
