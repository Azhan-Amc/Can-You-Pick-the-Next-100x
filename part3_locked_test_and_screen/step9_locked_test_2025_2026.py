"""
Step 9 - The locked final test: 2025-01 to 2026-09, opened ONCE.

Why now: Phase 1 closed on 2026-10-12 as a negative result (nothing beat holding BTC on 2020-2024).
The locked period is opened once to check that the negative result, and the base rates, hold on data
no rule was ever built on. Nothing is tuned after this run. Whatever it shows goes in the paper.

Rules, written on 2026-11-26 BEFORE any 2025-2026 price was downloaded
  Data      : Binance public archive, daily candles, USDT pairs, no leveraged tokens, no stablecoin/fiat base
              (same universe rule as Step 2a). Prices up to 2024-12 come from prices_2017_2024.zip (the frozen
              Step 2a files). 2025-01 to 2026-09 is downloaded here. Anything after 2026-09-30 is cut.
  Series    : same reused-name / gap cutting rule as Step 2b.

  H1 Base rates (descriptive, same definitions as Step 2b)
              Snapshots: the 1st of each month 2025-01 to 2025-09 (9 dates). Each followed 365 days, so every window
              ends by 2026-09-01. Reported for 0 / 100,000 / 1,000,000 USDT per day.

  H2 Buy every liquid coin, hold 12 months (the Step 4c hold rule, from the snapshot data)
              Coins with 1,000,000+ USDT/day, non-project tokens removed (NON_PROJECT below).
              Net multiple = end multiple x (1 - 0.8%)^2 (1.6% round trip); a coin that stops trading inside the
              window counts at its last close less 30%. BTC gets the same cost on the same snapshots.
              The same function is applied to the 2020-2023 snapshots, so both periods are on one footing.
              Random baskets: 10 coins per draw, 20,000 draws, seed 12345.
              PASS FOR THE NEGATIVE RESULT (written now): the liquid basket's mean net multiple over the 2025
              snapshots is below BTC's mean net multiple over the same snapshots.

  H3 Momentum, Step 3 rule unchanged (55-day high in, 20-day low out, max 10 positions, 1,000,000+ USDT/day,
              listed 60+ days, fill at next open), run from 2025-01-01 to 2026-09-30, account starts in cash.
              Costs 0.8 / 1.6 / 2.4% round trip. Baselines: BTC buy and hold, equal-weight basket, 200 random runs.
              PASS FOR THE NEGATIVE RESULT (written now): at 1.6% the rule ends below BTC buy and hold.

  Variant count: none added. Same rules, one new period.
  Fix 2026-11-26 (download only, before any result was printed): symbols with non-ASCII names are URL-encoded.

Usage (on your Mac, in this folder)
  python3 step9_locked_test_2025_2026.py
It downloads about 15,000 small files (several minutes; safe to stop and re-run), then prints every table,
saves them to results_2025_2026.md, and packs locked_test_results.zip to send back.
Uses only the Python standard library.
"""
import csv
import os
import random
import sys
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from statistics import mean, median

import base_rates as br
import fetch_prices as fp
import momentum_backtest as mb
from summarize_coins import NOT_PROJECTS
from summarize_universe import leveraged_symbols, load_rows

FROZEN_ZIP = "prices_2017_2024.zip"
FROZEN_DIR = os.path.join("data", "prices")              # frozen Step 2a files, 2017-08 to 2024-12
FULL_DIR = os.path.join("data", "prices_full")           # frozen files + 2025-01 to 2026-09
NEW_FIRST, NEW_LAST = "2025-01", "2026-09"
CUTOFF = "2026-09-30"
IS_SNAPS = (date(2020, 1, 1), date(2023, 12, 1))
OOS_SNAPS = (date(2025, 1, 1), date(2025, 9, 1))
MOM_PERIOD = (date(2025, 1, 1), date(2026, 9, 30))
OUT_MD = "results_2025_2026.md"
OUT_ZIP = "locked_test_results.zip"

NON_PROJECT = frozenset(["PAX", "USDS", "USDSB", "PAXG", "SUSD", "UST", "BETH", "WBTC", "WBETH", "BKRW", "BNSOL",
                         "USD1", "RLUSD", "BFUSD", "XUSD", "PYUSD", "USDE", "XAUT", "U", "EURI", "AEUR", "FDUSD"])
COST_SIDE = 0.008
DEAD_HAIRCUT = 0.30
LIQ = 1_000_000
N_DRAWS, BASKET_N, SEED = 20_000, 10, 12345

_out = []


def say(line=""):
    print(line)
    _out.append(line)


def table(headers, rows):
    say("| " + " | ".join(headers) + " |")
    say("|" + "---|" * len(headers))
    for r in rows:
        say("| " + " | ".join(str(c) for c in r) + " |")


# ------------------------------------------------------------------ data
def plan_pairs():
    rows = load_rows(fp.SYMBOLS_CSV)
    with_data = [r for r in rows if r["n_months"] > 0]
    flagged = leveraged_symbols(with_data)
    keep = [r for r in with_data if r["quote"] == "USDT" and r["symbol"] not in flagged
            and r["base"] not in NOT_PROJECTS and r["first_month"] <= NEW_LAST]
    return sorted(keep, key=lambda r: r["symbol"])


def read_rows(path):
    with open(path, newline="") as f:
        return {row["date"]: [row[k] for k in fp.PRICE_FIELDS] for row in csv.DictReader(f)}


def update_pair(r):
    """Frozen history (if any) + new months, written to FULL_DIR. Returns number of new months found."""
    sym = r["symbol"]
    out_path = os.path.join(FULL_DIR, sym + ".csv")
    if os.path.exists(out_path):
        return None
    frozen = os.path.join(FROZEN_DIR, sym + ".csv")
    by_date = read_rows(frozen) if os.path.exists(frozen) else {}
    first = max(r["first_month"], NEW_FIRST) if by_date else r["first_month"]
    last = min(r["last_month"], NEW_LAST)
    found = 0
    if first <= last:
        for m in fp.month_list(first, last):
            q = urllib.parse.quote(sym)  # some 2025-26 symbols use Chinese characters
            data = fp.fetch_bytes(f"{fp.BUCKET_URL}/data/spot/monthly/klines/{q}/1d/{q}-1d-{m}.zip")
            if data is None:
                continue
            found += 1
            rows, _ = fp.parse_month_zip(data)
            for row in rows:
                by_date[row[0]] = list(row)
    dates = sorted(d for d in by_date if d <= CUTOFF)
    if not dates:
        return 0
    tmp = out_path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(fp.PRICE_FIELDS)
        for d in dates:
            w.writerow(by_date[d])
    os.replace(tmp, out_path)
    return found


def build_data():
    if not os.path.isdir(FROZEN_DIR) or len(os.listdir(FROZEN_DIR)) < 400:
        with zipfile.ZipFile(FROZEN_ZIP) as z:
            z.extractall("data")
    os.makedirs(FULL_DIR, exist_ok=True)
    plan = plan_pairs()
    todo = [r for r in plan if not os.path.exists(os.path.join(FULL_DIR, r["symbol"] + ".csv"))]
    print(f"Pairs in the universe: {len(plan)} | already built: {len(plan) - len(todo)} | to build now: {len(todo)}")
    failed = []
    with ThreadPoolExecutor(max_workers=fp.MAX_WORKERS) as pool:
        futs = {pool.submit(update_pair, r): r["symbol"] for r in todo}
        for i, fut in enumerate(as_completed(futs), 1):
            try:
                fut.result()
            except Exception as e:
                failed.append(futs[fut])
                print(f"  FAILED {futs[fut]}: {e}")
            if i % 50 == 0:
                print(f"  {i}/{len(todo)} done")
    if failed:
        print(f"\n{len(failed)} pairs failed. Run the script again to retry them before reading any result.")
        sys.exit(1)
    return plan


# ------------------------------------------------------------------ H1 + H2
def base_rate_obs(first, last, tag):
    br.SNAP_FIRST, br.SNAP_LAST = first, last
    obs_path = os.path.join("data", f"base_rates_obs_{tag}.csv")
    say(f"\n## H1 - Base rates, snapshots {first} to {last} (Step 2b definitions)")
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        br.main(price_dir=FULL_DIR, obs_path=obs_path)
    for line in buf.getvalue().splitlines():
        say(line)
    with open(obs_path, newline="") as f:
        return list(csv.DictReader(f))


def net(o):
    m = float(o["end_mult"]) * (1 - COST_SIDE) ** 2
    return m * (1 - DEAD_HAIRCUT) if o["delisted"] == "1" else m


def hold_basket(obs, label):
    pos = [o for o in obs if float(o["vol30"]) >= LIQ and o["symbol"][:-4] not in NON_PROJECT]
    btc = {o["snapshot"]: float(o["end_mult"]) * (1 - COST_SIDE) ** 2 for o in obs if o["segment"] == "BTCUSDT#0"}
    by_snap = {}
    for o in pos:
        by_snap.setdefault(o["snapshot"], []).append(net(o))
    snaps = sorted(s for s in by_snap if s in btc)
    cohort = [mean(by_snap[s]) for s in snaps]
    nets = [net(o) for o in pos if o["snapshot"] in btc]
    rng = random.Random(SEED)
    draws = []
    for _ in range(N_DRAWS):
        s = rng.choice(snaps)
        pool = by_snap[s]
        pick = rng.sample(pool, BASKET_N) if len(pool) >= BASKET_N else pool
        draws.append(mean(pick))
    draws.sort()
    q = lambda p: draws[int(p * (len(draws) - 1))]
    return {"label": label, "snaps": len(snaps), "positions": len(nets), "coins": len({o["symbol"] for o in pos}),
            "mean_cohort": mean(cohort), "btc_mean": mean(btc[s] for s in snaps),
            "median_pos": median(nets), "below1": sum(1 for x in nets if x < 1) / len(nets),
            "lost80": sum(1 for x in nets if x <= 0.2) / len(nets), "x5": sum(1 for x in nets if x >= 5) / len(nets),
            "x10": sum(1 for x in nets if x >= 10) / len(nets),
            "beat_btc_cohorts": sum(1 for s, c in zip(snaps, cohort) if c > btc[s]) / len(snaps),
            "b_med": q(0.5), "b_p5": q(0.05), "b_p95": q(0.95), "b_below1": sum(1 for x in draws if x < 1) / len(draws)}


def pct(x):
    return f"{100 * x:.1f}%"


def mult(x):
    return f"{x:.2f}x"


# ------------------------------------------------------------------ H3
def momentum():
    mb.START = MOM_PERIOD[0].toordinal()
    mb.END = MOM_PERIOD[1].toordinal()
    segs = mb.load_universe(FULL_DIR)
    b = segs.get("BTCUSDT#0")
    if b is None or b["ords"][0] > mb.START or b["ords"][-1] < mb.END:
        say(f"BTCUSDT does not cover {MOM_PERIOD[0]} to {MOM_PERIOD[1]} without a cut. Stopping.")
        sys.exit(1)
    trades = mb.make_trades(segs, *mb.PRIMARY)
    elig = mb.eligible_by_day(segs)
    btc_trade = [("BTCUSDT#0", mb.START, mb.END, "close")]
    say(f"\n## H3 - Momentum 55/20, Step 3 rule unchanged, {MOM_PERIOD[0]} to {MOM_PERIOD[1]} ({len(segs)} coin pieces)")
    rows, verdict = [], None
    for c2 in mb.COSTS:
        c = c2 / 2
        st = mb.stats(mb.run_equity(trades, segs, c))
        btc = mb.stats(mb.run_equity(btc_trade, segs, c, slots=1))
        bsk = mb.stats(mb.basket_equity(segs, c))
        rng = random.Random(mb.SEED)
        finals = sorted(mb.run_equity(mb.random_trades(trades, segs, elig, rng)[0], segs, c)[-1] for _ in range(mb.N_RANDOM))
        ts = mb.trade_summary(trades, segs, c)
        rows.append([pct(c2), mult(st["mult"]), pct(st["mdd"]), f"{st['sharpe']:.2f}", ts["n"], pct(ts["win"]),
                     mult(btc["mult"]), pct(btc["mdd"]), mult(bsk["mult"]), pct(bsk["mdd"]),
                     f"{mult(median(finals))} ({mult(finals[int(0.05 * (len(finals) - 1))])} to {mult(finals[int(0.95 * (len(finals) - 1))])})"])
        if c2 == 0.016:
            verdict = st["mult"] < btc["mult"]
    table(["Round trip", "Strategy", "Worst drop", "Sharpe", "Trades", "Winners", "BTC hold", "BTC worst drop",
           "Equal-weight basket", "Basket worst drop", "Random coins, median (5%-95%)"], rows)
    return verdict


def main():
    build_data()
    say("# Step 9 - Locked final test, 2025-01 to 2026-09 (opened once)")
    say(f"Run on {date.today()}. Rules are in the header of step9_locked_test_2025_2026.py, written before the data existed here.")
    ins = base_rate_obs(*IS_SNAPS, "2020_2023")
    hold_in = hold_basket(ins, "2020-2023 snapshots (study period)")
    oos = base_rate_obs(*OOS_SNAPS, "2025")
    hold_out = hold_basket(oos, "2025 snapshots (locked period)")

    say("\n## H2 - Buy every liquid coin, hold 12 months (1.6% round trip, dead coins at last close less 30%)")
    rows = []
    for h in (hold_in, hold_out):
        rows.append([h["label"], h["snaps"], h["positions"], h["coins"], mult(h["mean_cohort"]), mult(h["btc_mean"]),
                     pct(h["beat_btc_cohorts"]), mult(h["median_pos"]), pct(h["below1"]), pct(h["lost80"]),
                     pct(h["x5"]), pct(h["x10"]), f"{mult(h['b_med'])} ({mult(h['b_p5'])} to {mult(h['b_p95'])})",
                     pct(h["b_below1"])])
    table(["Period", "Snapshots", "Positions", "Coins", "Basket mean", "BTC mean", "Snapshots basket beat BTC",
           "Median position", "Positions below 1x", "Lost 80%+", "5x+", "10x+", "Random 10 coins: median (5%-95%)",
           "Random 10 coins below 1x"], rows)
    v2 = hold_out["mean_cohort"] < hold_out["btc_mean"]

    v3 = momentum()

    say("\n## Verdicts (tests written before the run)")
    say(f"- H2 negative result holds on the locked period (basket mean below BTC): {'YES' if v2 else 'NO'}")
    say(f"- H3 negative result holds on the locked period (momentum at 1.6% below BTC hold): {'YES' if v3 else 'NO'}")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(_out) + "\n")
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(OUT_MD)
        for tag in ("2020_2023", "2025"):
            z.write(os.path.join("data", f"base_rates_obs_{tag}.csv"))
    print(f"\nSaved {OUT_MD} and {OUT_ZIP}. Send me {OUT_ZIP}.")


if __name__ == "__main__":
    main()
