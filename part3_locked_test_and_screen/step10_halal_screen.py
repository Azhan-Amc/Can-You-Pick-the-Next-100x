"""
Step 10 - An indicative Shariah screen of the coin universe, and whether it changes the odds.

The screen sorts every coin by what the project does, using the exclusions fixed by the author on 2026-10-13
(lending and interest, yield, derivatives and synthetics, insurance, exchange tokens, liquid staking,
liquidity-pool tokens) plus gambling and tokens that are not projects. It is a screen by project category,
not a fatwa, and it assumes the conditional-permissibility view of spot crypto (some scholars hold that no
cryptocurrency is permissible). The full list is printed so anyone can dispute a coin.

  EXCLUDED : the project's main activity is one of the excluded categories.
  DOUBTFUL : decentralised exchanges and AMMs (pools pay fees and often token emissions to liquidity providers),
             meme coins (no project, close to maysir), and a few mixed cases named below.
  PASS     : everything else (layer-1 and layer-2 networks, infrastructure, oracles, storage, gaming, payments...).

Outcome tables reuse the Step 2b observations and the Step 9 hold-basket rule (1.6% round trip, dead coins
at last close less 30%). Descriptive only.

Usage
  python step10_halal_screen.py data/base_rates_obs.csv            (2020-2023 snapshots)
  python step10_halal_screen.py data/base_rates_obs_2025.csv       (locked-period snapshots, after Step 9)
"""
import csv
import sys
from statistics import mean, median

from momentum_backtest import MEME_BASES

EXCLUDED = {
    "non-project (stablecoin, wrapped, gold, leveraged)": {
        "PAX", "PAXG", "SUSD", "UST", "USTC", "USDS", "USDSB", "BKRW", "WBTC", "WBETH", "BETH", "BNSOL", "BEAR", "BULL"},
    "exchange token": {"BNB", "FTT", "WRX", "MCO", "TKO"},
    "lending, borrowing or interest": {
        "AAVE", "LEND", "COMP", "MKR", "XVS", "CREAM", "JST", "QI", "RDNT", "TRU", "FOR", "DF", "OOKI", "BZRX",
        "KAVA", "HARD", "NEXO", "VGX", "BCC", "ANC", "LQTY", "HIFI", "RAMP", "SPELL", "WING", "BETA", "RGT", "ALCX"},
    "yield, leveraged yield or tranches": {
        "YFI", "YFII", "BIFI", "AUTO", "FARM", "BADGER", "CVX", "PENDLE", "ALPACA", "ALPHA", "BOND", "BEL",
        "CHESS", "ENA", "USUAL", "BB"},
    "derivatives, synthetics or leverage": {
        "DYDX", "GMX", "PERP", "SNX", "GNS", "MIR", "UMA", "AEVO", "BTCST", "LEVER", "LINA"},
    "liquid staking or restaking": {"LDO", "RPL", "FIS", "ETHFI", "REZ", "LISTA", "EIGEN", "JTO"},
    "insurance": {"WNXM"},
    "gambling": {"FUN", "WIN"},
}
DOUBTFUL_DEX = {
    "UNI", "SUSHI", "CAKE", "CRV", "BAL", "1INCH", "KNC", "ZRX", "DODO", "BNT", "COW", "JOE", "MDX", "QUICK",
    "ORCA", "RAY", "CETUS", "VELODROME", "BSW", "BAKE", "BURGER", "EPS", "EPX", "MAV", "HFT", "IDEX", "ORN",
    "SUN", "JUP"}
DOUBTFUL_OTHER = {"INJ", "NMR", "SSV", "ANKR", "TORN", "FXS", "FORTH", "UNFI", "TRIBE", "OM", "ACA"}

COST_SIDE, HAIRCUT, LIQ = 0.008, 0.30, 1_000_000


def category(base):
    for name, coins in EXCLUDED.items():
        if base in coins:
            return "EXCLUDED", name
    if base in DOUBTFUL_DEX:
        return "DOUBTFUL", "exchange or AMM (DEX)"
    if base in MEME_BASES:
        return "DOUBTFUL", "meme coin"
    if base in DOUBTFUL_OTHER:
        return "DOUBTFUL", "mixed or unclear"
    return "PASS", ""


def net(o):
    m = float(o["end_mult"]) * (1 - COST_SIDE) ** 2
    return m * (1 - HAIRCUT) if o["delisted"] == "1" else m


def summary(obs):
    n = len(obs)
    if not n:
        return None
    ends = [float(o["end_mult"]) for o in obs]
    nets = [net(o) for o in obs]
    return {"n": n, "coins": len({o["symbol"] for o in obs}),
            "delisted": sum(o["delisted"] == "1" for o in obs) / n,
            "lost80": sum(e <= 0.2 for e in ends) / n, "end5": sum(e >= 5 for e in ends) / n,
            "max5": sum(float(o["max_mult"]) >= 5 for o in obs) / n, "median": median(ends),
            "net_mean": mean(nets), "net_median": median(nets)}


def pct(x):
    return f"{100 * x:.1f}%"


def main(path):
    with open(path, newline="") as f:
        obs = list(csv.DictReader(f))
    bases = sorted({o["symbol"][:-4] for o in obs})
    cats = {b: category(b) for b in bases}
    print(f"## Step 10 - Indicative Shariah screen ({path})")
    print(f"\n### Table 1 - Coins by screen group ({len(bases)} coins observed)")
    print("| Group | Category | Coins | Examples |")
    print("|---|---|---|---|")
    groups = {}
    for b, (g, c) in cats.items():
        groups.setdefault((g, c), []).append(b)
    for (g, c), bs in sorted(groups.items(), key=lambda kv: (["PASS", "DOUBTFUL", "EXCLUDED"].index(kv[0][0]), kv[0][1])):
        print(f"| {g} | {c or 'passes'} | {len(bs)} | {', '.join(bs[:12])}{' ...' if len(bs) > 12 else ''} |")

    for liq_name, lv in (("all coins", 0), ("1,000,000+ USDT/day", LIQ)):
        print(f"\n### Table 2 - 12-month outcomes by screen group, {liq_name}")
        print("| Group | Coin-months | Coins | Delisted in window | Lost 80%+ | Ended 5x+ | Touched 5x+ | Median end | Net mean (1.6%, dead -30%) | Net median |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for g in ("PASS", "DOUBTFUL", "EXCLUDED", "PASS + DOUBTFUL", "ALL"):
            keep = {"PASS + DOUBTFUL": ("PASS", "DOUBTFUL"), "ALL": ("PASS", "DOUBTFUL", "EXCLUDED")}.get(g, (g,))
            sub = [o for o in obs if cats[o["symbol"][:-4]][0] in keep and float(o["vol30"]) >= lv]
            s = summary(sub)
            if s:
                print(f"| {g} | {s['n']} | {s['coins']} | {pct(s['delisted'])} | {pct(s['lost80'])} | {pct(s['end5'])} | "
                      f"{pct(s['max5'])} | {s['median']:.2f}x | {s['net_mean']:.2f}x | {s['net_median']:.2f}x |")

    print("\n### Table 3 - By start year, 1,000,000+ USDT/day: net mean (and median) per group")
    years = sorted({o["snapshot"][:4] for o in obs})
    print("| Group | " + " | ".join(years) + " |")
    print("|---|" + "---|" * len(years))
    for g in ("PASS", "DOUBTFUL", "EXCLUDED"):
        cells = []
        for y in years:
            s = summary([o for o in obs if o["snapshot"][:4] == y and cats[o["symbol"][:-4]][0] == g and float(o["vol30"]) >= LIQ])
            cells.append(f"{s['net_mean']:.2f}x ({s['net_median']:.2f}x)" if s else "-")
        print(f"| {g} | " + " | ".join(cells) + " |")

    print("\n### Full list (for review)")
    for g in ("EXCLUDED", "DOUBTFUL"):
        for b, (gg, c) in sorted(cats.items()):
            if gg == g:
                print(f"- {b}: {g.lower()}, {c}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/base_rates_obs.csv")
