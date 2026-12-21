"""
Step 4b - Do the nine traits TOGETHER predict big pumps and big failures? Walk-forward test. NO trading rule.

Reads data/step4a_obs.csv (made by step4a_pump_study.py). No network.
Writes data/step4b_predictions.csv (every test coin-month with its two scores).

Fixed BEFORE looking at any result
  Inputs        : the 9 traits of Step 4a, each turned into its rank among the coins of the SAME month
                  (0 to 1, then centred), plus a flag for "has a 365-day history" (missing 365-day return = middle rank).
  Models (2)    : two logistic regressions, same inputs, ridge penalty 1.0, nothing tuned.
                  UP   predicts "touched 5x in the next 365 days".
                  FAIL predicts "ended at 0.2x or less, or stopped trading".
  Walk-forward  : test quarters are 2022-Q1 to 2023-Q4 (8 quarters, 24 monthly snapshots). Before each quarter the
                  models are refitted using ONLY snapshots whose 365-day window had already finished before that
                  quarter began (snapshot + 365 days earlier than the quarter start). Earlier snapshots only, expanding.
                  Test snapshots from 2020-2021 do not exist: there is no earlier data to train on.
  Evaluation    : in every test month the coins are sorted by each model's score and cut in 5 equal groups.
                  Q5 = highest score. Pooled over the 24 months we compare the groups with the whole universe.
                  Months are resampled with replacement 1000 times (seed 12345) to get a range for the lift.
  Rule for "SIGNAL": for the model's own target (UP: touched 5x; FAIL: failed), the lift of Q5 over the whole
                  universe has a 5th percentile above 1.0 AND Q5 beats the universe in at least 16 of the 24 months.
                  Otherwise: no signal.
  Honest limits : (1) The test years are 2022-2023, the hard period (5.8% touched 5x). (2) Step 4a looked at the
                  same 2022-2023 outcomes, so nothing here is a clean first look. No trait was chosen or dropped because
                  of 4a: all nine are used. (3) Neighbouring months overlap, so the range is too narrow, not too wide.
                  (4) 2 models, 8 refits each. Nothing else is tried.

Usage
  python step4b_walkforward.py
"""
import csv
import math
import os
import random
from datetime import date
from statistics import median

from step4a_pump_study import FEATURE_KEYS, FEATURES  # the traits and their names come from 4a

OBS_PATH = os.path.join("data", "step4a_obs.csv")
PRED_PATH = os.path.join("data", "step4b_predictions.csv")
HORIZON = 365
RIDGE = 1.0
N_BOOT = 1000
SEED = 12345
N_GROUPS = 5
MIN_MONTHS_BEATEN = 16
TEST_QUARTERS = [date(y, m, 1).toordinal() for y in (2022, 2023) for m in (1, 4, 7, 10)]
INPUT_NAMES = [label for _, label in FEATURES] + ["has a 365-day history"]
MODELS = (("UP", "touched"), ("FAIL", "failed"))


# ---------------------------------------------------------------- data
def load_obs(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            row = {"snap": date.fromisoformat(r["snapshot"]).toordinal(), "symbol": r["symbol"], "segment": r["segment"],
                   "touched": int(r["touched"]), "failed": int(r["failed"]), "end": float(r["end_mult"])}
            for k in FEATURE_KEYS:
                row[k] = float(r[k]) if r[k] != "" else None
            rows.append(row)
    return rows


def add_inputs(rows):
    """Rank of each trait among the same month's coins, centred and scaled to -1..+1, plus the history flag."""
    by_snap = {}
    for r in rows:
        by_snap.setdefault(r["snap"], []).append(r)
    for snap_rows in by_snap.values():
        for r in snap_rows:
            r["x"] = [0.0] * (len(FEATURE_KEYS) + 1)
            r["x"][-1] = 0.0 if r["ret_365"] is None else 1.0
        for j, key in enumerate(FEATURE_KEYS):
            have = sorted((r for r in snap_rows if r[key] is not None), key=lambda r: (r[key], r["segment"]))
            n = len(have)
            for pos, r in enumerate(have):
                r["x"][j] = (2.0 * pos / (n - 1) - 1.0) if n > 1 else 0.0


# ---------------------------------------------------------------- model
def sigmoid(z):
    z = max(-35.0, min(35.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def solve(a, b):
    """Solve a x = b by Gaussian elimination with pivoting (small systems)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError("singular system")
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][k] * x[k] for k in range(i + 1, n))) / m[i][i]
    return x


def fit(xs, ys, ridge=RIDGE, iters=12):
    """Logistic regression with a ridge penalty (bias not penalised), by Newton steps. Returns weights, bias first."""
    d = len(xs[0]) + 1
    w = [0.0] * d
    for _ in range(iters):
        grad = [0.0] * d
        hess = [[0.0] * d for _ in range(d)]
        for x, y in zip(xs, ys):
            row = [1.0] + x
            p = sigmoid(sum(wi * ri for wi, ri in zip(w, row)))
            g, h = y - p, p * (1 - p)
            for i in range(d):
                grad[i] += g * row[i]
                ri_h = h * row[i]
                hi = hess[i]
                for j in range(i, d):
                    hi[j] += ri_h * row[j]
        for i in range(d):
            for j in range(i):
                hess[i][j] = hess[j][i]
            if i > 0:
                grad[i] -= ridge * w[i]
                hess[i][i] += ridge
            else:
                hess[i][i] += 1e-9
        step = solve(hess, grad)
        w = [wi + si for wi, si in zip(w, step)]
        if max(abs(s) for s in step) < 1e-7:
            break
    return w


def score(w, x):
    return sigmoid(w[0] + sum(wi * xi for wi, xi in zip(w[1:], x)))


def train_rows(rows, quarter_start):
    """Only snapshots whose 365-day window finished before the quarter began."""
    return [r for r in rows if r["snap"] + HORIZON < quarter_start]


def walk_forward(rows):
    """Adds r['p_UP'], r['p_FAIL'] to every test row. Returns (test rows, weights per model per quarter, train sizes)."""
    tests, weights, sizes = [], {m: [] for m, _ in MODELS}, []
    for q, qs in enumerate(TEST_QUARTERS):
        qe = TEST_QUARTERS[q + 1] if q + 1 < len(TEST_QUARTERS) else date(2024, 1, 1).toordinal()
        train = train_rows(rows, qs)
        test = [r for r in rows if qs <= r["snap"] < qe]
        if not train or not test:
            continue
        sizes.append((qs, len(train), len(test)))
        xs = [r["x"] for r in train]
        for name, target in MODELS:
            w = fit(xs, [r[target] for r in train])
            weights[name].append(w)
            for r in test:
                r["p_" + name] = score(w, r["x"])
        tests += test
    return tests, weights, sizes


# ---------------------------------------------------------------- evaluation
def assign_groups(tests, name):
    by_snap = {}
    for r in tests:
        by_snap.setdefault(r["snap"], []).append(r)
    for snap_rows in by_snap.values():
        ranked = sorted(snap_rows, key=lambda r: (r["p_" + name], r["segment"]))
        n = len(ranked)
        for pos, r in enumerate(ranked):
            r["g_" + name] = min(N_GROUPS - 1, pos * N_GROUPS // n)
    return by_snap


def month_counts(by_snap, name, target):
    """Per month: totals and, for every group, (n, hits)."""
    out = []
    for snap in sorted(by_snap):
        rs = by_snap[snap]
        groups = [[0, 0] for _ in range(N_GROUPS)]
        for r in rs:
            g = groups[r["g_" + name]]
            g[0] += 1
            g[1] += r[target]
        out.append({"n": len(rs), "hits": sum(r[target] for r in rs), "groups": groups})
    return out


def pooled_lift(months, g):
    n, hits = sum(m["n"] for m in months), sum(m["hits"] for m in months)
    gn, gh = sum(m["groups"][g][0] for m in months), sum(m["groups"][g][1] for m in months)
    if not n or not hits or not gn:
        return None
    return (gh / gn) / (hits / n)


def bootstrap(months, g, rng):
    vals = []
    for _ in range(N_BOOT):
        sample = [months[rng.randrange(len(months))] for _ in months]
        v = pooled_lift(sample, g)
        if v is not None:
            vals.append(v)
    vals.sort()
    if not vals:
        return None, None, None
    return vals[int(0.05 * (len(vals) - 1))], vals[len(vals) // 2], vals[int(0.95 * (len(vals) - 1))]


def months_beaten(months, g, higher=True):
    k = 0
    for m in months:
        if not m["n"] or not m["groups"][g][0]:
            continue
        base, grp = m["hits"] / m["n"], m["groups"][g][1] / m["groups"][g][0]
        k += (grp > base) if higher else (grp < base)
    return k


def pct(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def report(rows):
    tests, weights, sizes = walk_forward(rows)
    if not tests:
        print("No test coin-months (not enough history to train).")
        return None
    print(f"\n## Step 4b - Walk-forward test of the nine traits together ({len(tests)} test coin-months, 2022-01 to 2023-12)")
    print("\n### Table 1 - Training and test sizes (refit each quarter on windows that had already finished)")
    print("| Test quarter starts | Training coin-months | Test coin-months |")
    print("|---|---|---|")
    for qs, ntr, nte in sizes:
        print(f"| {date.fromordinal(qs)} | {ntr} | {nte} |")

    verdicts = {}
    rng = random.Random(SEED)
    for name, target in MODELS:
        by_snap = assign_groups(tests, name)
        months = month_counts(by_snap, name, target)
        label = "touched 5x" if target == "touched" else "failed (0.2x or less, or stopped trading)"
        print(f"\n### Table - Model {name} (predicts: {label}); groups by this model's score, Q5 = highest")
        print("| Group | Coin-months | Touched 5x | Failed | Median end multiple |")
        print("|---|---|---|---|---|")
        for g in range(N_GROUPS):
            sub = [r for r in tests if r["g_" + name] == g]
            print(f"| Q{g + 1} | {len(sub)} | {pct(sum(r['touched'] for r in sub) / len(sub))} | "
                  f"{pct(sum(r['failed'] for r in sub) / len(sub))} | {median(r['end'] for r in sub):.2f}x |")
        print(f"| All | {len(tests)} | {pct(sum(r['touched'] for r in tests) / len(tests))} | "
              f"{pct(sum(r['failed'] for r in tests) / len(tests))} | {median(r['end'] for r in tests):.2f}x |")
        lo, mid, hi = bootstrap(months, N_GROUPS - 1, rng)
        beat = months_beaten(months, N_GROUPS - 1, higher=True)
        lo1, mid1, hi1 = bootstrap(months, 0, rng)
        beat1 = months_beaten(months, 0, higher=False)
        ok = lo is not None and lo > 1.0 and beat >= MIN_MONTHS_BEATEN
        verdicts[name] = ok
        fmt = lambda a, b, c: "n/a" if a is None else f"{b:.2f} (range {a:.2f} to {c:.2f})"
        print(f"- Lift of Q5 over the whole universe on its own target: {fmt(lo, mid, hi)}. Q5 beat the universe in {beat} of {len(months)} months.")
        print(f"- Lift of Q1 over the whole universe on the same target: {fmt(lo1, mid1, hi1)}. Q1 was below the universe in {beat1} of {len(months)} months.")
        print(f"- Verdict (written before the run): {'SIGNAL' if ok else 'no signal'}")

    print("\n### Table - What the models lean on (average over the 8 refits; positive = higher rank in this trait raises the score)")
    print("| Input | UP: average weight | UP: refits positive | FAIL: average weight | FAIL: refits positive |")
    print("|---|---|---|---|---|")
    for j, nm in enumerate(INPUT_NAMES):
        cells = []
        for name, _ in MODELS:
            ws = [w[j + 1] for w in weights[name]]
            cells += [f"{sum(ws) / len(ws):+.2f}", f"{sum(1 for x in ws if x > 0)} of {len(ws)}"]
        print(f"| {nm} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    print("\nReading: a SIGNAL here is a description of 2022-2023, not a trading rule. It still has to be tested with costs, "
          "and nothing from 2025 on has been used.")
    return tests, verdicts


def main(obs_path=OBS_PATH, pred_path=PRED_PATH):
    if not os.path.exists(obs_path):
        print(f"{obs_path} not found. Run step4a_pump_study.py first.")
        return
    rows = load_obs(obs_path)
    if not rows:
        print("The observation file is empty.")
        return
    add_inputs(rows)
    res = report(rows)
    if res is None:
        return
    tests, _ = res
    os.makedirs(os.path.dirname(pred_path) or ".", exist_ok=True)
    with open(pred_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["snapshot", "symbol", "p_up", "p_fail", "group_up", "group_fail", "touched", "failed", "end_mult"])
        for r in tests:
            w.writerow([date.fromordinal(r["snap"]).isoformat(), r["symbol"], f"{r['p_UP']:.5f}", f"{r['p_FAIL']:.5f}",
                        r["g_UP"] + 1, r["g_FAIL"] + 1, r["touched"], r["failed"], f"{r['end']:.6g}"])
    print(f"\nEvery test coin-month with its two scores is saved in {pred_path}.")


if __name__ == "__main__":
    main()
