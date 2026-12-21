"""
Step 3 - Momentum alone (breakout trend following). No venture ideas, no extra filters.

Question: does a simple, fixed breakout rule make money on this universe AFTER fees,
and does it beat doing nothing clever (BTC, an equal-weight basket, random picks)?

Reads data/prices/*.csv (Step 2a). No network. Uses 2020-01-01 to 2024-12-31 only.
The locked final test (2025-01 to 2026-09) is never touched: the script refuses to run if it finds any later date.

Rules, fixed BEFORE looking at any result
  Universe on a day : a coin (series piece, same cutting rule as Step 2b) listed for at least 60 days and with
                      a median traded value of at least 1,000,000 USDT per day over the last 30 days.
                      Memes are NOT removed (see the separate split at the end).
  Signal            : at the CLOSE of day t. Entry if close(t) is higher than every close of the previous 55 days.
                      Exit if close(t) is lower than every close of the previous 20 days.
  Fill              : at the OPEN of day t+1 (never at the price that created the signal).
  Portfolio         : long only, spot, equal weight: each new position = 1/10 of the account value, maximum 10 at once.
                      If more than the free slots signal on the same day, the most liquid coins go first.
                      Unused slots stay in cash (no interest).
  Delisted          : a position in a coin whose data ends is sold at its last close.
  End of study      : positions still open on 2024-12-31 are sold at that close, with the exit fee.
  Costs             : paid on every buy and every sell. Three fixed levels of round trip: 0.8%, 1.6%, 2.4%
                      (0.4%, 0.8%, 1.2% per side). Slippage is inside these numbers.
  Neighbours        : 30/10 and 100/40 breakouts, shown ONLY to see if the result is stable. The main rule stays 55/20.
  Baselines         : (1) BTC buy and hold, (2) equal-weight basket of the same universe, rebalanced monthly,
                      cost paid on what is traded, (3) random coins: the same number of trades on the same days
                      with the same holding times, but the coin is picked at random from the universe (200 runs).
  Memes             : declared list MEME_BASES below, written before results. Used only for the last split.
  Variant count     : 3 breakout settings x 3 cost levels, plus 3 runs without memes = 12 strategy runs. Nothing else.

Usage
  python momentum_backtest.py
"""
import csv
import math
import os
import random
from bisect import bisect_left, bisect_right
from datetime import date
from statistics import mean, median, pstdev

from base_rates import make_segments

PRICE_DIR = os.path.join("data", "prices")
TRADES_PATH = os.path.join("data", "step3_trades.csv")

START = date(2020, 1, 1).toordinal()
END = date(2024, 12, 31).toordinal()   # LOCKED: nothing later is ever used
COSTS = (0.008, 0.016, 0.024)          # round trip
MAX_POS = 10
MIN_VOL = 1_000_000
MIN_AGE = 60
PARAMS = ((55, 20), (30, 10), (100, 40))
PRIMARY = (55, 20)
N_RANDOM = 200
SEED = 12345
MEME_BASES = frozenset([
    "DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "BOME", "MEME", "BABYDOGE", "1MBABYDOGE", "1000SATS",
    "1000CAT", "NEIRO", "TURBO", "PNUT", "GOAT", "MOODENG", "MEW", "DOGS", "CATI", "HMSTR", "TRUMP",
    "SAMO", "BANANAS31", "1000CHEEMS", "ACT", "SLERF", "1000FLOKI",
    "1000SHIB", "1000PEPE", "1000BONK", "POPCAT", "BRETT", "MOG",
])


# ---------------------------------------------------------------- loading
def load_universe(price_dir, drop_memes=False):
    """Returns {segment id: segment}. A segment has symbol, ords, open, close, qv, vol30, idx (date -> position)."""
    segs = {}
    for name in sorted(os.listdir(price_dir)):
        if not name.endswith(".csv"):
            continue
        symbol = name[:-4]
        if drop_memes and symbol[:-4] in MEME_BASES:
            continue
        ords, opn, close, qv = [], [], [], []
        with open(os.path.join(price_dir, name), newline="") as f:
            for row in csv.DictReader(f):
                ords.append(date.fromisoformat(row["date"]).toordinal())
                opn.append(float(row["open"]))
                close.append(float(row["close"]))
                qv.append(float(row["quote_volume"]))
        if not ords:
            continue
        if ords[-1] > END:
            raise RuntimeError(f"{name} has data after 2024-12-31: the locked period must not be used")
        for a, b in zip(ords, ords[1:]):
            if b <= a:
                raise ValueError(f"dates are not increasing in {name}")
        pieces, _ = make_segments(symbol, ords, close, qv, split=True)
        for p in pieces:
            k0 = bisect_left(ords, p["ords"][0])
            n = len(p["ords"])
            vol30 = [median(p["qv"][max(0, i - 29): i + 1]) for i in range(n)]
            segs[p["id"]] = {"symbol": symbol, "ords": p["ords"], "open": opn[k0: k0 + n], "close": p["close"],
                             "qv": p["qv"], "vol30": vol30, "idx": {o: i for i, o in enumerate(p["ords"])}}
    return segs


# ---------------------------------------------------------------- signals and trades
def signals(seg, n_in, n_out):
    """Returns (entry fill days -> vol30 on the signal day, sorted exit fill days)."""
    o, c, v = seg["ords"], seg["close"], seg["vol30"]
    entries, exits = {}, []
    for i in range(len(o) - 1):
        if o[i + 1] != o[i] + 1:
            continue                      # no price the next day: nothing to fill at
        if i >= n_out and c[i] < min(c[i - n_out: i]):
            exits.append(o[i + 1])
        if i >= n_in and o[i] - o[0] >= MIN_AGE and v[i] >= MIN_VOL and c[i] > max(c[i - n_in: i]):
            entries[o[i + 1]] = v[i]
    return entries, exits


def make_trades(segs, n_in, n_out):
    """Trade list [(segment id, entry day, exit day, kind)]. kind 'open' = sold at that day's open, 'close' = at its close."""
    cand, exits = {}, {}
    for sid, s in segs.items():
        ent, ex = signals(s, n_in, n_out)
        exits[sid] = ex
        for d, vol in ent.items():
            if START <= d <= END:
                cand.setdefault(d, []).append((-vol, sid))
    held, trades = {}, []                 # held: segment id -> first day its slot is free again
    for d in range(START, END + 1):
        held = {k: fd for k, fd in held.items() if fd > d}
        free = MAX_POS - len(held)
        if free <= 0 or d not in cand:
            continue
        for _, sid in sorted(cand[d]):
            if free <= 0:
                break
            if sid in held:
                continue
            ex = exits[sid]
            k = bisect_right(ex, d)
            if k < len(ex):
                day, kind, free_day = ex[k], "open", ex[k]
            else:
                day, kind = segs[sid]["ords"][-1], "close"
                free_day = day + 1
            trades.append((sid, d, day, kind))
            held[sid] = free_day
            free -= 1
    return trades


def eligible_by_day(segs):
    """For every fill day: the segments that satisfy the universe rule on the signal day."""
    out = {}
    for sid, s in segs.items():
        o, v = s["ords"], s["vol30"]
        for i in range(len(o) - 1):
            if o[i + 1] == o[i] + 1 and START <= o[i + 1] <= END and o[i] - o[0] >= MIN_AGE and v[i] >= MIN_VOL:
                out.setdefault(o[i + 1], []).append(sid)
    for d in out:
        out[d].sort()
    return out


# ---------------------------------------------------------------- account simulation
def run_equity(trades, segs, c, slots=MAX_POS):
    """Daily account value from START to END (starts at 1.0). c = cost per side."""
    entries = {}
    for t in trades:
        entries.setdefault(t[1], []).append(t)
    cash, active, prev_eq, eq = 1.0, [], 1.0, []
    for d in range(START, END + 1):
        keep = []
        for t, v, lc in active:
            s = segs[t[0]]
            k = s["idx"].get(d)
            if t[3] == "open" and t[2] == d:
                v *= s["open"][k] / lc
                cash += v * (1 - c)
                continue
            if k is not None:
                v *= s["close"][k] / lc
                lc = s["close"][k]
            if t[3] == "close" and t[2] == d:
                cash += v * (1 - c)
                continue
            keep.append((t, v, lc))
        active = keep
        for t in entries.get(d, []):
            s = segs[t[0]]
            k = s["idx"][d]
            size = min(cash, prev_eq / slots)
            cash -= size
            v = size * (1 - c) * s["close"][k] / s["open"][k]
            if t[3] == "close" and t[2] == d:
                cash += v * (1 - c)
            else:
                active.append((t, v, s["close"][k]))
        prev_eq = cash + sum(a[1] for a in active)
        eq.append(prev_eq)
    return eq


def trade_multiple(t, segs, c):
    """Net multiple of one trade after both fees."""
    s = segs[t[0]]
    entry = s["open"][s["idx"][t[1]]]
    k = s["idx"][t[2]]
    exit_price = s["open"][k] if t[3] == "open" else s["close"][k]
    return exit_price / entry * (1 - c) ** 2


def basket_equity(segs, c):
    """Equal-weight basket of the universe, rebalanced on the 1st of each month at the open. Cost on what is traded."""
    cash, held, eq = 1.0, {}, []        # held: segment id -> [value, last price]
    for d in range(START, END + 1):
        if date.fromordinal(d).day == 1:
            for sid, h in held.items():
                s = segs[sid]
                k = s["idx"].get(d)
                if k is not None:
                    h[0] *= s["open"][k] / h[1]
                    h[1] = s["open"][k]
            total = cash + sum(h[0] for h in held.values())
            elig = []
            for sid, s in segs.items():
                k, kp = s["idx"].get(d), s["idx"].get(d - 1)
                if k is not None and kp is not None and d - 1 - s["ords"][0] >= MIN_AGE and s["vol30"][kp] >= MIN_VOL:
                    elig.append(sid)
            if elig:
                target = total / len(elig)
                keep = set(elig)
                traded = sum(abs(target - held[sid][0]) if sid in held else target for sid in elig)
                traded += sum(h[0] for sid, h in held.items() if sid not in keep)
                total -= c * traded
                held = {sid: [total / len(elig), segs[sid]["open"][segs[sid]["idx"][d]]] for sid in elig}
                cash = 0.0
            else:
                total -= c * sum(h[0] for h in held.values())
                held, cash = {}, total
        for sid in list(held):
            s = segs[sid]
            k = s["idx"].get(d)
            if k is None:
                continue
            h = held[sid]
            h[0] *= s["close"][k] / h[1]
            h[1] = s["close"][k]
            if d == s["ords"][-1] and d < END:      # coin stopped trading: sold at its last close
                cash += h[0] * (1 - c)
                del held[sid]
        eq.append(cash + sum(h[0] for h in held.values()))
    eq[-1] = cash + sum(h[0] for h in held.values()) * (1 - c)   # sold at the end, with the fee
    return eq


def random_trades(trades, segs, elig, rng):
    """Same entry days and holding times as `trades`, but the coin is picked at random from the universe."""
    out, held, skipped = [], {}, 0
    for sid, e, x, kind in sorted(trades, key=lambda t: t[1]):
        held = {k: fd for k, fd in held.items() if fd > e}
        pool = [p for p in elig.get(e, []) if p not in held]
        if not pool:
            skipped += 1
            continue
        pick = rng.choice(pool)
        s = segs[pick]
        target = e + max(1, x - e)
        k = bisect_left(s["ords"], target)
        if target <= END and k < len(s["ords"]) and s["ords"][k] > e:
            day, knd, free_day = s["ords"][k], "open", s["ords"][k]
        else:
            day, knd = s["ords"][-1], "close"
            free_day = day + 1
        out.append((pick, e, day, knd))
        held[pick] = free_day
    return out, skipped


# ---------------------------------------------------------------- statistics
def stats(eq):
    mult = eq[-1]
    years = len(eq) / 365.0
    rets = [eq[0] - 1.0] + [eq[i] / eq[i - 1] - 1.0 for i in range(1, len(eq))]
    peak, mdd = 1.0, 0.0
    for v in eq:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1.0)
    sd = pstdev(rets)
    return {"mult": mult, "cagr": mult ** (1 / years) - 1 if mult > 0 else -1.0, "mdd": mdd,
            "sharpe": mean(rets) / sd * math.sqrt(365) if sd > 0 else 0.0}


def year_returns(eq):
    out, prev = {}, 1.0
    for y in range(2020, 2025):
        last = date(y, 12, 31).toordinal() - START
        out[y] = eq[last] / prev - 1.0
        prev = eq[last]
    return out


def trade_summary(trades, segs, c):
    mults = [trade_multiple(t, segs, c) for t in trades]
    if not mults:
        return {"n": 0, "win": 0.0, "median": 0.0, "best": 0.0, "avg_pos": 0.0}
    days = sum(t[2] - t[1] + (1 if t[3] == "close" else 0) for t in trades)
    return {"n": len(mults), "win": sum(1 for m in mults if m > 1) / len(mults), "median": median(mults),
            "best": max(mults), "avg_pos": days / (END - START + 1)}


def pct(x):
    return f"{x * 100:.1f}%"


def mult(x):
    return f"{x:.2f}x"


# ---------------------------------------------------------------- report
def main(price_dir=PRICE_DIR, trades_path=TRADES_PATH, n_random=N_RANDOM):
    if not os.path.isdir(price_dir) or not any(n.endswith(".csv") for n in os.listdir(price_dir)):
        print(f"No price files found in {price_dir}. Run fetch_prices.py first.")
        return
    segs = load_universe(price_dir)
    if "BTCUSDT#0" not in segs or segs["BTCUSDT#0"]["ords"][0] > START or segs["BTCUSDT#0"]["ords"][-1] < END:
        print("BTCUSDT must cover 2020-01-01 to 2024-12-31 without a cut. Stopping.")
        return
    sides = [c / 2 for c in COSTS]
    print(f"\n## Step 3 - Momentum alone ({len(segs)} coin pieces, 2020-01-01 to 2024-12-31)")
    print("Rules are written at the top of momentum_backtest.py. Breakouts are decided on closes and filled at the next open.")

    all_trades = {p: make_trades(segs, *p) for p in PARAMS}
    trades = all_trades[PRIMARY]
    elig = eligible_by_day(segs)

    print(f"\n### Table 1 - Main rule ({PRIMARY[0]}-day high in, {PRIMARY[1]}-day low out), max {MAX_POS} positions")
    print("| Round-trip cost | Final account | Per year | Worst drop | Sharpe | Trades | Winners | Median trade | Best trade | Avg. positions |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    strat_eq = {}
    for c2, c in zip(COSTS, sides):
        strat_eq[c2] = run_equity(trades, segs, c)
        st, ts = stats(strat_eq[c2]), trade_summary(trades, segs, c)
        print(f"| {pct(c2)} | {mult(st['mult'])} | {pct(st['cagr'])} | {pct(st['mdd'])} | {st['sharpe']:.2f} | {ts['n']} | "
              f"{pct(ts['win'])} | {mult(ts['median'])} | {mult(ts['best'])} | {ts['avg_pos']:.1f} |")

    print("\n### Table 2 - Against doing nothing clever (same period, same costs)")
    print("| Round-trip cost | Strategy | BTC buy and hold | Equal-weight basket | Random coins, same days and holding times (median, 5%-95%) | Random runs that beat the strategy |")
    print("|---|---|---|---|---|---|")
    btc_trade = [("BTCUSDT#0", START, END, "close")]
    skipped_total = 0
    for c2, c in zip(COSTS, sides):
        btc = stats(run_equity(btc_trade, segs, c, slots=1))["mult"]
        bsk = stats(basket_equity(segs, c))["mult"]
        rng = random.Random(SEED)
        finals = []
        for _ in range(n_random):
            rt, sk = random_trades(trades, segs, elig, rng)
            skipped_total += sk
            finals.append(run_equity(rt, segs, c)[-1])
        finals.sort()
        lo, hi = finals[int(0.05 * (len(finals) - 1))], finals[int(0.95 * (len(finals) - 1))]
        beat = sum(1 for x in finals if x >= strat_eq[c2][-1]) / len(finals)
        print(f"| {pct(c2)} | {mult(strat_eq[c2][-1])} | {mult(btc)} | {mult(bsk)} | "
              f"{mult(median(finals))} ({mult(lo)} to {mult(hi)}) | {pct(beat)} |")
    print(f"({n_random} random runs per cost level, seed {SEED}. Trades with nobody to pick from: {skipped_total} in total.)")

    print("\n### Table 3 - Neighbouring settings (stability check only, not a search for a better rule)")
    print("| Setting | Round-trip cost | Final account | Per year | Worst drop | Sharpe | Trades |")
    print("|---|---|---|---|---|---|---|")
    for p in PARAMS:
        for c2, c in zip(COSTS, sides):
            st = stats(run_equity(all_trades[p], segs, c))
            print(f"| {p[0]}/{p[1]} | {pct(c2)} | {mult(st['mult'])} | {pct(st['cagr'])} | {pct(st['mdd'])} | {st['sharpe']:.2f} | {len(all_trades[p])} |")

    print("\n### Table 4 - Year by year at 1.6% round trip")
    btc_y = year_returns(run_equity(btc_trade, segs, COSTS[1] / 2, slots=1))
    bsk_y = year_returns(basket_equity(segs, COSTS[1] / 2))
    st_y = year_returns(strat_eq[COSTS[1]])
    print("| Year | Strategy | BTC buy and hold | Equal-weight basket |")
    print("|---|---|---|---|")
    for y in range(2020, 2025):
        print(f"| {y} | {pct(st_y[y])} | {pct(btc_y[y])} | {pct(bsk_y[y])} |")

    print("\n### Table 5 - Does it all depend on a few trades? (1.6% round trip)")
    c = sides[1]
    ranked = sorted(trades, key=lambda t: -trade_multiple(t, segs, c))
    print("| Trades removed | Final account | Per year |")
    print("|---|---|---|")
    for n in (0, 1, 3, 5, 10):
        rest = [t for t in trades if t not in ranked[:n]]
        st = stats(run_equity(rest, segs, c))
        print(f"| best {n} | {mult(st['mult'])} | {pct(st['cagr'])} |")
    print("Best 5 trades: " + ", ".join(f"{segs[t[0]]['symbol']} {date.fromordinal(t[1])} {mult(trade_multiple(t, segs, c))}" for t in ranked[:5]))

    print("\n### Table 6 - Memes (list fixed in the script before results)")
    meme_n = sum(1 for t in trades if segs[t[0]]["symbol"][:-4] in MEME_BASES)
    print(f"Share of the main rule's trades that are memes: {pct(meme_n / len(trades)) if trades else 'n/a'} ({meme_n} of {len(trades)})")
    nm = load_universe(price_dir, drop_memes=True)
    nm_trades = make_trades(nm, *PRIMARY)
    print("| Round-trip cost | With memes | Without memes | Trades without memes |")
    print("|---|---|---|---|")
    for c2, c in zip(COSTS, sides):
        print(f"| {pct(c2)} | {mult(strat_eq[c2][-1])} | {mult(run_equity(nm_trades, nm, c)[-1])} | {len(nm_trades)} |")

    os.makedirs(os.path.dirname(trades_path) or ".", exist_ok=True)
    with open(trades_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "entry_date", "exit_date", "exit_kind", "net_multiple_at_1.6pct"])
        for t in trades:
            w.writerow([segs[t[0]]["symbol"], date.fromordinal(t[1]), date.fromordinal(t[2]), t[3],
                        f"{trade_multiple(t, segs, sides[1]):.4f}"])
    print(f"\nEvery trade of the main rule is saved in {trades_path}.")


if __name__ == "__main__":
    main()