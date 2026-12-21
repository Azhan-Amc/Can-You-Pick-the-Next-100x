"""
Exposure report - What does a basket of N coins held for 12 months look like, and how much capital should go into it?

NOT an edge test and NOT a signal. It takes the 12-month results of every liquid coin that was a candidate on the 1st of each month
(2020-01 to 2023-12, 8,213 positions, the same ones as Step 4c's "hold" rule) and asks: if you had picked N of them at random in
the same month and put equal money in each, what range of outcomes would you have seen? The picks are random because no rule
tested so far (Steps 3 to 4e) could choose better than random.

Reads data/hold_positions.csv (entry_date, symbol, kind, raw_multiple). No network.

Fixed BEFORE looking at any result
  Position value : raw 12-month multiple, times (1 - 0.30) if the coin stopped trading before 12 months (as in Step 4c),
                   times (1 - 0.008)^2 for a 1.6% round-trip cost. "20x" means 20x or more AFTER this.
  Basket         : N coins drawn at random, without repeats, from ONE month's candidates; equal money in each; held 12 months.
                   Basket multiple = average of the N position values. N = 5, 10, 20, 50. A month with fewer than N candidates is not used for that N.
  Draws          : 20,000 per N per group, seed 12345. The month is drawn uniformly. Groups: ALL (48 months), A = starts in 2020-2021
                   (24), B = starts in 2022-2023 (24). Candidates are the Step 4c universe (listed 60+ days, median traded value 1M+ USDT/day).
  Share of capital: f = fraction of total capital put in the basket, the rest in cash: total multiple = 1 - f + f x basket multiple.
  Growth-optimal share: the f in 0%, 5% ... 100% that maximises the average log of the total multiple over the draws (N = 10).
                   Shown for ALL, A and B. It is a description of the past, not a recommendation.
  Five-year paths: N = 10, each year a new basket drawn from ALL months independently, proceeds reinvested; 10,000 paths, seed 12346.
                   Independence is NOT realistic: real years are linked by the market cycle.
  Variant count  : none beyond the grids above. Nothing is tuned.
  Limits         : one big crypto cycle (about four independent years); winners are rare, so every figure involving 20x rests on 72 positions;
                   Binance-listed coins only; no halal screen; a position size of 1,000 USDT is assumed to fill at the opening price;
                   dead-coin loss is an assumption; random picks mean the report contains no signal, by design.
                   This is information, not financial advice.

Usage
  python exposure_report.py
"""
import csv
import math
import os
import random
from collections import defaultdict
from datetime import date

POS_PATH = os.path.join("data", "hold_positions.csv")
HAIRCUT = 0.30
COST_RT = 0.016
NS = (5, 10, 20, 50)
TRIALS = 20_000
SEED = 12345
PATH_SEED = 12346
PATHS = 10_000
YEARS = 5
BIG = 20.0
START_CAPITAL = 10_000
SHARES = (0.10, 0.25, 0.50, 1.00)
GRID = [i / 20 for i in range(21)]
SPLIT = date(2022, 1, 1)


def load_positions(path):
    """{entry_date: [net multiple, ...]} after the dead-coin haircut and the round-trip cost."""
    k = (1 - COST_RT / 2) ** 2
    out = defaultdict(list)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            m = float(r["raw_multiple"])
            if r["kind"] == "stopped":
                m *= (1 - HAIRCUT)
            out[date.fromisoformat(r["entry_date"])].append((r["symbol"], m * k))
    return out


def groups(by_date):
    return {"ALL": {d: v for d, v in by_date.items()},
            "A (starts 2020-2021)": {d: v for d, v in by_date.items() if d < SPLIT},
            "B (starts 2022-2023)": {d: v for d, v in by_date.items() if d >= SPLIT}}


def draw_baskets(cohorts, n, trials, rng):
    """List of (basket multiple, number of positions >= 20x, best position) from random baskets of n positions."""
    months = [v for v in cohorts.values() if len(v) >= n]
    if not months:
        return []
    out = []
    for _ in range(trials):
        pick = rng.sample(rng.choice(months), n)
        vals = [m for _, m in pick]
        out.append((sum(vals) / n, sum(1 for v in vals if v >= BIG), max(vals)))
    return out


def pctile(xs, p):
    s = sorted(xs)
    return s[int(p * (len(s) - 1))]


def kelly(ms, grid=GRID):
    """The share f on the grid with the highest average log(1 - f + f*M). Returns (f, average log growth)."""
    best = None
    for f in grid:
        g = sum(math.log(1 - f + f * m) for m in ms) / len(ms)
        if best is None or g > best[1] + 1e-15:
            best = (f, g)
    return best


def path_sim(ms, f, years, paths, rng):
    """Five-year compounding with a fresh independent basket each year. Returns a list of (final multiple, worst year-end drawdown, years >= 3x)."""
    out = []
    for _ in range(paths):
        c, peak, worst, big = 1.0, 1.0, 0.0, 0
        for _y in range(years):
            m = rng.choice(ms)
            big += m >= 3.0
            c *= (1 - f + f * m)
            peak = max(peak, c)
            worst = min(worst, c / peak - 1)
        out.append((c, worst, big))
    return out


def x(v, d=2):
    return f"{v:.{d}f}x"


def pc(v, d=1):
    return f"{v * 100:.{d}f}%"


def usd(v):
    return f"{v:,.0f}"


def report(path=POS_PATH, trials=TRIALS, paths=PATHS):
    by_date = load_positions(path)
    grp = groups(by_date)
    allpos = [(d, s, m) for d, v in by_date.items() for s, m in v]
    print(f"\n## Exposure report - random baskets held 12 months ({len(allpos)} positions, {len(by_date)} monthly starts, 1.6% round-trip cost)")

    print("\n### Table 1 - The positions themselves (value after cost, dead coins less 30%), by start year")
    print("| Start year | Positions | 2x or more | 5x or more | 10x or more | 20x or more | 50x or more | Lost 80% or more | Different coins at 20x or more |")
    print("|---|---|---|---|---|---|---|---|---|")
    for y in (2020, 2021, 2022, 2023, None):
        sub = [(s, m) for d, s, m in allpos if y is None or d.year == y]
        n = len(sub)
        if n == 0:
            continue
        big = {s for s, m in sub if m >= BIG}
        print(f"| {y or 'All'} | {n} | {pc(sum(1 for _, m in sub if m >= 2) / n)} | {pc(sum(1 for _, m in sub if m >= 5) / n)} | "
              f"{pc(sum(1 for _, m in sub if m >= 10) / n)} | {pc(sum(1 for _, m in sub if m >= 20) / n, 2)} | "
              f"{pc(sum(1 for _, m in sub if m >= 50) / n, 2)} | {pc(sum(1 for _, m in sub if m <= 0.2) / n)} | {len(big)} |")

    draws = {}
    for gi, (gname, coh) in enumerate(grp.items()):
        for n in NS:
            draws[(gname, n)] = draw_baskets(coh, n, trials, random.Random(SEED + 1000 * gi + n))

    print(f"\n### Table 2 - Equal-money baskets of N random coins, 12 months ({trials:,} draws each). Basket multiple = account multiple")
    print("| Group | N | Chance at least one coin is 20x or more | Chance at least one is 10x or more | 5th percentile | 25th | Median | 75th | 95th | Average | Chance below 1x | Chance below 0.5x | Chance 2x or more |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for gname in grp:
        for n in NS:
            d = draws[(gname, n)]
            if not d:
                print(f"| {gname} | {n} | not enough coins in a month |" + " |" * 10)
                continue
            ms = [m for m, _, _ in d]
            print(f"| {gname} | {n} | {pc(sum(1 for _, c, _ in d if c >= 1) / len(d))} | {pc(sum(1 for _, _, b in d if b >= 10) / len(d))} | "
                  f"{x(pctile(ms, .05))} | {x(pctile(ms, .25))} | {x(pctile(ms, .5))} | {x(pctile(ms, .75))} | {x(pctile(ms, .95))} | "
                  f"{x(sum(ms) / len(ms))} | {pc(sum(1 for m in ms if m < 1) / len(ms))} | {pc(sum(1 for m in ms if m < .5) / len(ms))} | "
                  f"{pc(sum(1 for m in ms if m >= 2) / len(ms))} |")

    print(f"\n### Table 3 - Your example: {usd(START_CAPITAL)} USDT split into 10 equal positions of {usd(START_CAPITAL / 10)}, held 12 months")
    print("| Group | Chance at least one position is 20x or more | 5th percentile | 25th | Median | 75th | 95th | Average | Median if at least one position hit 20x | Median if none did |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for gname in grp:
        d = draws[(gname, 10)]
        if not d:
            continue
        hit = [m for m, c, _ in d if c >= 1]
        miss = [m for m, c, _ in d if c < 1]
        ms = [m for m, _, _ in d]
        cond = usd(START_CAPITAL * pctile(hit, .5)) if len(hit) >= 30 else "too few"
        cond2 = usd(START_CAPITAL * pctile(miss, .5)) if len(miss) >= 30 else "too few"
        print(f"| {gname} | {pc(len(hit) / len(d))} | {usd(START_CAPITAL * pctile(ms, .05))} | {usd(START_CAPITAL * pctile(ms, .25))} | "
              f"{usd(START_CAPITAL * pctile(ms, .5))} | {usd(START_CAPITAL * pctile(ms, .75))} | {usd(START_CAPITAL * pctile(ms, .95))} | "
              f"{usd(START_CAPITAL * sum(ms) / len(ms))} | {cond} | {cond2} |")

    print("\n### Table 4 - How much of your total capital goes into the 10-coin basket (rest in cash): total capital multiple after 12 months")
    print("| Group | Share in the basket | 5th percentile | Median | 95th percentile | Chance total capital falls more than 20% | Chance total capital falls more than 50% |")
    print("|---|---|---|---|---|---|---|")
    for gname in ("ALL", "B (starts 2022-2023)"):
        ms = [m for m, _, _ in draws[(gname, 10)]]
        for f in SHARES:
            tot = [1 - f + f * m for m in ms]
            print(f"| {gname} | {pc(f, 0)} | {x(pctile(tot, .05))} | {x(pctile(tot, .5))} | {x(pctile(tot, .95))} | "
                  f"{pc(sum(1 for t in tot if t < .8) / len(tot))} | {pc(sum(1 for t in tot if t < .5) / len(tot))} |")

    print("\n### Table 5 - Growth-optimal share of capital in the 10-coin basket (maximises average log growth over the draws; a description of the past)")
    print("| Group | Growth-optimal share | Half of it | Average log growth at the optimum |")
    print("|---|---|---|---|")
    for gname in grp:
        ms = [m for m, _, _ in draws[(gname, 10)]]
        f, g = kelly(ms)
        print(f"| {gname} | {pc(f, 0)} | {pc(f / 2, 0)} | {g:+.3f} |")

    print(f"\n### Table 6 - Five years in a row, a fresh 10-coin basket each year ({paths:,} paths, years drawn independently from ALL months)")
    print("| Share of capital in the basket | Median final capital | 5th percentile | 95th percentile | Chance of ending below the start | Chance of a year-end drop of more than 50% from a peak | Chance of at least one year of 3x or more |")
    print("|---|---|---|---|---|---|---|")
    ms_all = [m for m, _, _ in draws[("ALL", 10)]]
    for f in SHARES:
        ps = path_sim(ms_all, f, YEARS, paths, random.Random(PATH_SEED))
        fin = [c for c, _, _ in ps]
        print(f"| {pc(f, 0)} | {usd(START_CAPITAL * pctile(fin, .5))} | {usd(START_CAPITAL * pctile(fin, .05))} | {usd(START_CAPITAL * pctile(fin, .95))} | "
              f"{pc(sum(1 for c in fin if c < 1) / len(fin))} | {pc(sum(1 for _, w, _ in ps if w < -.5) / len(ps))} | "
              f"{pc(sum(1 for _, _, b in ps if b >= 1) / len(ps))} |")
    print("\nFigures start from a capital of 10,000 USDT. Table 6 draws every year independently from all 48 starts, which mixes boom and bust years "
          "more evenly than real life does.")


def main(path=POS_PATH):
    if not os.path.exists(path):
        print(f"{path} not found.")
        return
    report(path)


if __name__ == "__main__":
    main()
