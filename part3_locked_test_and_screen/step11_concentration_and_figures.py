"""
Step 11 - How concentrated are the gains? And the two figures for the paper.

Descriptive only. Reads the Step 2b observations (one coin bought on the 1st of a month, held 365 days).
  - Share of coin-months that end below 1x.
  - Concentration: sort coin-months by gain (end multiple - 1), best first. The smallest share of them whose
    gains add up to the net gain of ALL coin-months together (the idea of Bessembinder 2018 for stocks).
    The rest, taken together, lost money.
  - Figure 1: share of coins listed each year on Binance that have since stopped trading (Step 0 table).
  - Figure 2: distribution of 12-month multiples (log scale), all coins and 1,000,000+ USDT/day.

Usage
  python step11_concentration_and_figures.py data/base_rates_obs.csv [label]
"""
import csv
import math
import sys


def concentration(ends):
    gains = sorted((e - 1 for e in ends), reverse=True)
    total, cum = sum(gains), 0.0
    for i, g in enumerate(gains, 1):
        cum += g
        if cum >= total:
            return i / len(gains), total / len(gains)
    return 1.0, total / len(gains)


def report(path, label):
    with open(path, newline="") as f:
        obs = list(csv.DictReader(f))
    print(f"## Step 11 - Concentration of gains ({label})")
    print("| Set | Coin-months | Ended below 1x | Ended below 0.5x | Mean gain | Smallest share of coin-months that explains the whole net gain |")
    print("|---|---|---|---|---|---|")
    for name, lv in (("all coins", 0), ("1,000,000+ USDT/day", 1_000_000)):
        ends = [float(o["end_mult"]) for o in obs if float(o["vol30"]) >= lv]
        share, mg = concentration(ends)
        print(f"| {name} | {len(ends)} | {100 * sum(e < 1 for e in ends) / len(ends):.1f}% | "
              f"{100 * sum(e < 0.5 for e in ends) / len(ends):.1f}% | {100 * mg:+.0f}% | {100 * share:.1f}% |")
    return obs


def figures(obs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "serif", "font.size": 9})

    # Figure 1: from the Step 0 table in results_log.md (coins listed each year, share ended by 2026-09)
    years = list(range(2017, 2027))
    ended = [68.0, 69.9, 63.6, 57.9, 55.5, 50.8, 43.0, 32.6, 20.2, 8.6]
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    ax.bar(years, ended, color="#3b4b5c", width=0.65)
    for x, y in zip(years, ended):
        ax.text(x, y + 1.2, f"{y:.0f}%", ha="center", fontsize=7.5)
    ax.set_ylabel("Ended by Sept. 2026 (%)")
    ax.set_xticks(years)
    ax.set_ylim(0, 80)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("figure1_coins_ended.pdf")

    # Figure 2: distribution of 12-month end multiples
    fig, ax = plt.subplots(figsize=(6.2, 2.8))
    bins = [10 ** (k / 10) for k in range(-30, 21)]
    for name, lv, col in (("All coins", 0, "#9aa7b4"), ("1,000,000+ USDT/day", 1_000_000, "#1d4a37")):
        ends = [max(float(o["end_mult"]), 10 ** -3) for o in obs if float(o["vol30"]) >= lv]
        w = [100 / len(ends)] * len(ends)
        ax.hist(ends, bins=bins, weights=w, histtype="step", linewidth=1.4, color=col, label=name)
    ax.set_xscale("log")
    ax.axvline(1, color="black", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Value after 12 months (multiple of the entry price, log scale)")
    ax.set_ylabel("Share of coin-months (%)")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("figure2_twelve_month_multiples.pdf")
    print("Saved figure1_coins_ended.pdf and figure2_twelve_month_multiples.pdf")


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/base_rates_obs.csv"
    obs = report(path, sys.argv[2] if len(sys.argv) > 2 else "2020-2023 snapshots")
    if "2025" not in path:
        figures(obs)
