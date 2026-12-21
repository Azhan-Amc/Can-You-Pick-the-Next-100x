import csv, io, math, os, random, sys, tempfile
from contextlib import redirect_stdout
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from scipy import stats
import momentum_backtest as mb
import step6_winner_rates as s6
import step7_yearly_traits as S

tmp = tempfile.mkdtemp()
DEND = date(2024, 12, 31)


def write(pdir, sym, start, closes, qvs):
    os.makedirs(pdir, exist_ok=True)
    with open(os.path.join(pdir, sym + ".csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "open", "high", "low", "close", "quote_volume"])
        for t, (p, q) in enumerate(zip(closes, qvs)):
            w.writerow([(start + timedelta(days=t)).isoformat(), repr(float(p)), repr(float(p)), repr(float(p)), repr(float(p)), repr(float(q))])


# ---- 1. ranks / spearman against scipy (with ties) ----
rng = np.random.default_rng(1)
xs = list(rng.integers(0, 8, 60).astype(float)); ys = list(rng.normal(size=60))
assert np.allclose(S.ranks(xs), stats.rankdata(xs))
assert abs(S.spearman(xs, ys) - stats.spearmanr(xs, ys)[0]) < 1e-9
assert S.spearman([1, 1, 1, 1], [1, 2, 3, 4]) is None
z = S.zscores(S.ranks(ys)); assert abs(np.mean(z)) < 1e-12 and abs(np.std(z) - 1) < 1e-12
print("OK ranks, spearman, z-scores vs scipy")

# ---- 2. traits of one random-walk coin against an independent numpy computation ----
r = np.random.default_rng(7)
L = date(2021, 2, 1)
n = 600
c = 10 * np.exp(np.cumsum(r.normal(0, 0.03, n)))
q = np.exp(r.normal(13.5, 0.7, n))
bstart = date(2017, 8, 17); nb = (DEND - bstart).days + 1
bc = 100 * np.exp(np.cumsum(r.normal(0, 0.02, nb)))
p1 = os.path.join(tmp, "p1")
write(p1, "BTCUSDT", bstart, list(bc), [1e9] * nb)
write(p1, "XUSDT", L, list(c), list(q))
segs = mb.load_universe(p1)
btc = (segs["BTCUSDT#0"]["ords"], segs["BTCUSDT#0"]["close"])
row = S.entry_traits(segs["XUSDT#0"], btc)
e = 90
bi = (L + timedelta(days=e) - bstart).days
exp = {"log_price": math.log10(c[e]), "log_value": math.log10(np.median(q[e - 29:e + 1])), "ret_7_90": c[e] / c[7] - 1,
       "ret_30": c[e] / c[e - 30] - 1, "vol_30": np.std(np.diff(np.log(c))[e - 30:e]),
       "vol_trend": np.median(q[e - 29:e + 1]) / np.median(q[1:31]), "dist_high": c[e] / c[:e + 1].max(),
       "btc_ret_90": bc[bi] / bc[bi - 90] - 1}
for k, v in exp.items():
    assert row[k] is not None and abs(row[k] - v) < 1e-9 * max(1, abs(v)), (k, row[k], v)
peak = max(c[e + 1:e + 366]) / c[e]
assert abs(row["peak"] - max(peak, 1)) < 1e-9 and abs(row["logpeak"] - math.log(row["peak"])) < 1e-12 and row["year"] == 2021
assert row["entry"] == L + timedelta(days=90)
print("OK all 8 traits, peak, entry year vs independent numpy")

# ---- 3. pooled S, drop-one-year, perm p on synthetic rows ----
def synth(effects, seed, n=40):
    g = random.Random(seed); rows = []
    for yi, eff in enumerate(effects):
        for i in range(n):
            x = g.gauss(0, 1)
            rows.append({"year": 2019 + yi, "x": x, "logpeak": eff * x + g.gauss(0, 1), "peak": 2.0, "liquid": True, "symbol": f"S{yi}_{i}"})
    return rows

rows = synth([0.8, 0.8, 0.8, 0.8, 0.8], 3)
sc = S.year_scores(S.by_year(rows, "x"), "x")
rhos = {y: stats.spearmanr([r["x"] for r in rows if r["year"] == y], [r["logpeak"] for r in rows if r["year"] == y])[0] for y in sc}
assert all(abs(S.judge(rows, "x", 200)["years"][y][0] - rhos[y]) < 1e-9 for y in sc)
s_ind = sum(rhos[y] * 40 for y in rhos) / (40 * len(rhos))
assert abs(S.pooled_s(sc) - s_ind) < 1e-9
assert abs(S.pooled_s(sc, skip=2021) - np.mean([rhos[y] for y in rhos if y != 2021])) < 1e-9
j = S.judge(rows, "x", 1000); assert j["verdict"] == "PASS" and j["p"] < 0.005 and all(j["conds"]), j
# one reversed year: still passes ("all but one"); two reversed: fails sign rule
j1 = S.judge(synth([0.8, 0.8, 0.8, 0.8, -0.8], 4), "x", 500); assert j1["conds"][0] and j1["years"][2023][0] < 0
j2 = S.judge(synth([0.8, 0.8, 0.8, -0.8, -0.8], 5), "x", 500); assert not j2["conds"][0] and j2["verdict"] == "no"
# effect only in one year: leave-one-year-out must fail
j3 = S.judge(synth([0, 0, 1.5, 0, 0], 11), "x", 500); assert not j3["conds"][2] and j3["verdict"] == "no", j3
# no effect anywhere
j4 = S.judge(synth([0, 0, 0, 0, 0], 7), "x", 1000); assert j4["verdict"] == "no" and j4["p"] > 0.005, j4
# too few years / small years
assert S.judge(synth([0.8, 0.8], 8), "x", 100)["verdict"] == "not enough years"
assert S.judge(synth([0.8] * 5, 9, n=20), "x", 100)["verdict"] == "not enough years"
# constant trait
for r_ in rows: r_["flat"] = 1.0
assert S.judge(rows, "flat", 100)["verdict"] == "not enough years"
# perfect world: p must be the smallest possible
perf = [{"year": 2019 + i // 40, "x": i % 40, "logpeak": float(i % 40), "peak": 2.0, "liquid": True} for i in range(200)]
jp = S.judge(perf, "x", 300); assert abs(jp["s"] - 1) < 1e-9 and abs(jp["p"] - 1 / 301) < 1e-12
# same seed -> same p
assert S.judge(rows, "x", 300)["p"] == S.judge(rows, "x", 300)["p"]
print("OK pooled S, drop-one-year, sign rule, one-year effect fails, null fails, small/constant handled, perm p")

# ---- 4. terciles ----
th = S.terciles(synth([0.8] * 5, 10), "x")
assert sum(len(t) for t in th) == 200 and all(len(t) in range(60, 75) for t in th)
mean = lambda g: sum(r["x"] for r in g) / len(g)
assert mean(th[0]) < mean(th[1]) < mean(th[2])
print("OK terciles")

# ---- 5. end-to-end mock worlds through files, entry years 2019-2023 ----
YEAR_MULT = {2019: 1.0, 2020: 1.0, 2021: 0.7, 2022: 0.4, 2023: 0.8}   # year level shifts


def world(name, effect):
    pdir = os.path.join(tmp, name)
    g = random.Random(11)
    write(pdir, "BTCUSDT", date(2017, 8, 17), [100.0] * ((DEND - date(2017, 8, 17)).days + 1), [1e9] * ((DEND - date(2017, 8, 17)).days + 1))
    for y in YEAR_MULT:
        for k in range(38):
            start = date(y, 1, 1) + timedelta(days=g.randrange(0, 150))
            u = (0.8 * k / 37 + 0.2 * g.random()) if effect else g.random()
            m = 1 + (0.2 + 2.6 * u) * YEAR_MULT[y]                      # peak between 1.2x and 3.8x (< the 5x cut)
            p0 = 1.0 + k * 0.37
            days = (DEND - start).days + 1
            closes = [p0 if t < 100 else (p0 * m if t < 110 else p0) for t in range(days)]
            write(pdir, f"C{y}N{k:02d}USDT", start, closes, [2e6] * days)
    return pdir

for name, effect in (("pass_world", True), ("null_world", False)):
    pdir = world(name, effect)
    segs = mb.load_universe(pdir)
    rows = S.collect(segs)
    assert len(rows) == 5 * 38 and {r["year"] for r in rows} == set(YEAR_MULT), len(rows)
    assert all(r["liquid"] for r in rows)
    # price is the only trait that moves in this world (flat paths, flat BTC): others have no ranking power
    out = os.path.join(tmp, name + ".csv"); buf = io.StringIO()
    with redirect_stdout(buf): res = S.report(rows, 1000, out)
    o = buf.getvalue()
    assert "Table 6" in o and "Table 5" in o and len(list(csv.DictReader(open(out)))) == len(rows)
    if effect:
        assert res[("log_price", "LIQUID")]["verdict"] == "PASS" and res[("log_price", "ALL")]["verdict"] == "PASS", res[("log_price", "LIQUID")]
        assert "Gate: PASS" in o and "Traits passing in LIQUID: log_price" in o, o[-600:]
    else:
        assert all(v["verdict"] != "PASS" for v in res.values()), {k: v.get("p") for k, v in res.items()}
        assert "Gate: FAIL - no trait passes" in o
    # constant traits (flat BTC, flat prices) are not usable and must not crash or pass
    assert res[("btc_ret_90", "ALL")]["verdict"] == "not enough years" and res[("vol_30", "ALL")]["verdict"] == "not enough years"
    if name == "pass_world":
        print(o[:1800])
print("OK end-to-end pass world passes on log_price only, null world has no pass, constant traits handled")

# ---- 6. lock and empty folder ----
with open(os.path.join(tmp, "pass_world", "ZUSDT.csv"), "w") as f:
    f.write("date,open,high,low,close,quote_volume\n2025-01-01,1,1,1,1,1\n")
try:
    mb.load_universe(os.path.join(tmp, "pass_world")); print("LOCK NOT ENFORCED")
except RuntimeError:
    print("OK lock")
ed = os.path.join(tmp, "empty"); os.makedirs(ed); S.main(ed)
