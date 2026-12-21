import csv, io, math, os, random, sys, tempfile
from contextlib import redirect_stdout
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import momentum_backtest as mb
import step7_yearly_traits as s7
import step8_rule_backtest as S

tmp = tempfile.mkdtemp()
DEND = date(2024, 12, 31)


def write(pdir, sym, start, price, qv=2e6, days=None):
    os.makedirs(pdir, exist_ok=True)
    n = (DEND - start).days + 1 if days is None else min(days, (DEND - start).days + 1)
    with open(os.path.join(pdir, sym + ".csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "open", "high", "low", "close", "quote_volume"])
        for t in range(n):
            p = float(price(t))
            w.writerow([(start + timedelta(days=t)).isoformat(), repr(p), repr(p), repr(p), repr(p), repr(float(qv))])


# ---- 1. exits on hand-made paths ----
p1 = os.path.join(tmp, "p1"); L = date(2021, 1, 1)
def up_then_drop(t):                # entry 10; 20 on day 100; 14 on 101; 12.5 on 102 (<= 65% of 20); 15 afterwards
    return 10 if t <= 99 else (20 if t == 100 else (14 if t == 101 else (12.5 if t == 102 else 15)))
def early_drop(t): return 10 if t <= 90 else (6 if t == 91 else 8)           # 6 <= 65% of 10
def slow_dead(t): return 10                                                    # data ends on day 200
def flat(t): return 10
write(p1, "BTCUSDT", date(2017, 8, 17), lambda t: 100, 1e9)
write(p1, "UPUSDT", L, up_then_drop); write(p1, "DROPUSDT", L, early_drop)
write(p1, "DEADUSDT", L, slow_dead, days=201); write(p1, "FLATUSDT", L, flat)
segs = mb.load_universe(p1)
g = lambda sym, ex, dl=0.3: S.gross_multiple(segs[sym + "USDT#0"], ex, dl)
assert abs(g("UP", "HOLD") - 1.5) < 1e-12 and abs(g("UP", "TRAIL") - 1.25) < 1e-12
assert abs(g("DROP", "TRAIL") - 0.6) < 1e-12 and abs(g("DROP", "HOLD") - 0.8) < 1e-12
assert abs(g("DEAD", "HOLD") - 0.7) < 1e-12 and abs(g("DEAD", "TRAIL") - 0.7) < 1e-12
assert abs(g("DEAD", "HOLD", 0.0) - 1.0) < 1e-12 and abs(g("DEAD", "HOLD", 1.0)) < 1e-12
assert abs(g("FLAT", "HOLD") - 1.0) < 1e-12 and abs(g("FLAT", "TRAIL") - 1.0) < 1e-12
print("OK exits: hold, trailing stop (also from the entry close), dead coin 0/30/100% loss")

# ---- 2. BTC benchmark ----
bo = list(range(date(2020, 1, 1).toordinal(), date(2022, 1, 1).toordinal()))
bc = [100.0 + (o - bo[0]) for o in bo]
row = {"entry": date(2020, 6, 1)}
e = row["entry"].toordinal()
assert abs(S.btc_net(row, (bo, bc)) - (bc[e + 365 - bo[0]] / bc[e - bo[0]]) * (1 - 0.008)) < 1e-12
assert S.btc_net({"entry": date(2021, 6, 1)}, (bo, bc)) is None          # window runs past the BTC data
print("OK BTC benchmark")

# ---- 3. selection is point-in-time ----
def mk(i, day, v): return {"symbol": f"S{i:03d}USDT", "entry": date(2020, 1, 1) + timedelta(days=day), "year": (date(2020, 1, 1) + timedelta(days=day)).year, "x": v}
early = [mk(i, i * 5, 100 - i) for i in range(20)]                       # 20 projects, days 0..95
late = [mk(100, 300, 87.5), mk(101, 301, 50.0), mk(102, 302, 95.5)]      # all 20 earlier ones are within the last 365 days
fl = {r["symbol"]: (r, s) for r, s in S.select(early + late, "x")}
pool_at_300 = sorted(r["x"] for r in early)                                # 81..100
thr = pool_at_300[math.ceil(20 / 3) - 1]                                   # 7th smallest = 87
assert thr == 87
assert fl["S100USDT"][1] is False and fl["S101USDT"][1] is True and fl["S102USDT"][1] is False
assert fl["S101USDT"][0]["x"] == 50.0
# the first 15 projects have fewer than 15 earlier ones -> not eligible; project 15 has exactly 15 earlier ones
assert "S014USDT" not in fl and "S015USDT" in fl and len(fl) == 5 + 3
# changing LATER projects does not change earlier decisions
fl2 = {r["symbol"]: s for r, s in S.select(early + late[:1], "x")}
assert all(fl2[k] == fl[k][1] for k in fl2)
# entering on the same day as the project does not count as earlier; old ones fall out after 365 days
same = [mk(i, 0, 100 - i) for i in range(20)] + [mk(50, 0, 1.0)]
assert S.select(same, "x") == []
far = early + [mk(60, 5 * 19 + 366, 1.0)]
assert all(r["symbol"] != "S060USDT" for r, _ in S.select(far, "x"))
# a missing trait is skipped
nn = [dict(r) for r in early] + [dict(mk(70, 200, None))]
assert all(r["symbol"] != "S070USDT" for r, _ in S.select(nn, "x"))
print("OK selection: lowest third of the last 365 days, strictly earlier, no look-ahead, warm-up, missing values")

# ---- 4. verdict logic on made-up trades ----
def world(edge, seed, years=(2020, 2021, 2022, 2023), n=45, btc=1.0, giants=0, base=0.0, stress_drop=0.0):
    g = random.Random(seed); main, stress = [], []
    for y in years:
        for i in range(n):
            sel = i % 3 == 0
            ln = base + g.gauss(0, 0.5) + (edge if sel else 0.0)
            for s_list, d in ((main, 0.0), (stress, stress_drop if sel else 0.0)):
                s_list.append({"symbol": f"{y}{i}", "year": y, "sel": sel, "net": math.exp(ln - d), "btc": btc,
                               "ln": ln - d, "lx": ln - d - math.log(btc), "entry": date(y, 1, 1) + timedelta(days=i)})
    if giants:
        sel_t = sorted([t for t in main if t["sel"]], key=lambda t: t["year"])[:giants]
        for t in sel_t:
            t["net"] = 100.0; t["ln"] = math.log(100.0); t["lx"] = t["ln"] - math.log(btc)
        for a, b in zip(main, stress): b.update({k: a[k] for k in ("net", "ln", "lx")}) if b["symbol"] in {t["symbol"] for t in sel_t} else None
    return main, stress

m, st = world(0.4, 1); j = S.judge(m, st, 1000)
assert j["verdict"] == "PASS" and all(j["conds"]) and j["p"] < 0.01 and j["d"] > 0.1, j
m, st = world(0.0, 2); j = S.judge(m, st, 1000); assert j["verdict"] == "no" and not j["conds"][1], j
m, st = world(0.4, 3, btc=2.0); j = S.judge(m, st, 1000); assert j["conds"][1] and not j["conds"][2] and j["verdict"] == "no", j   # beats baseline, not BTC
m, st = world(0.4, 4, stress_drop=0.5); j = S.judge(m, st, 1000); assert all(j["conds"][:4]) and not j["conds"][4] and j["verdict"] == "no", j
m, st = world(0.0, 5, base=-0.3, btc=0.6, giants=3); j = S.judge(m, st, 1000); assert j["conds"][2] and not j["conds"][3] and j["verdict"] == "no", j
m, st = world(0.4, 6, years=(2020, 2021)); j = S.judge(m, st, 500); assert not j["conds"][0] and j["verdict"] == "no", j      # only 2 usable years
assert S.judge([], [])["verdict"] == "no"
d1, p1_ = S.excess_and_p(m, 300); d2, p2_ = S.excess_and_p(m, 300); assert (d1, p1_) == (d2, p2_)
# D by hand for a tiny case: 2 years
tiny = [{"year": 2020, "sel": True, "ln": 1.0}, {"year": 2020, "sel": False, "ln": 0.0}, {"year": 2021, "sel": True, "ln": 0.5}, {"year": 2021, "sel": False, "ln": 0.5}]
d, p = S.excess_and_p(tiny, 100); assert abs(d - ((1.0 - 0.5) + (0.5 - 0.5)) / 2) < 1e-12
print("OK verdicts: pass world, null, beats baseline but not BTC, fails stress, three giants, too few years, D by hand")

# ---- 5. end-to-end mock worlds through files ----
def build(name, edge):
    pdir = os.path.join(tmp, name); g = random.Random(5); info = {}
    write(pdir, "BTCUSDT", date(2017, 8, 17), lambda t: 100, 1e9)
    for k in range(420):
        start = date(2019, 1, 1) + timedelta(days=4 * k)
        a = -0.5 + 2.5 * g.random()                                             # return since day 7
        u = (a + 0.5) / 2.5
        f = min(4.5, math.exp(1.3 * (1 - u) + g.gauss(0, 0.2))) if edge else min(4.5, math.exp(1.3 * g.random() + g.gauss(0, 0.2)))
        sym = f"M{k:03d}USDT"; info[sym] = (start, a, f)
        write(pdir, sym, start, lambda t, a=a, f=f: 10 if t < 90 else (10 * (1 + a) if t == 90 else 10 * (1 + a) * f), days=500)
    write(pdir, "PAXUSDT", date(2019, 6, 1), lambda t: 1.0, days=500)
    return pdir, info

for name, edge in (("edge", True), ("null", False)):
    pdir, info = build(name, edge)
    segs = mb.load_universe(pdir)
    b = segs["BTCUSDT#0"]; btc = (b["ords"], b["close"])
    rows = s7.collect(segs)
    assert any(r["symbol"] == "PAXUSDT" for r in rows) and all(r["symbol"] != "PAXUSDT" for r in S.universe(rows))
    uni = S.universe(rows)
    flagged = S.select(uni, "ret_7_90")
    # independent re-computation of the selection from the generating numbers
    ent = {s: v[0] + timedelta(days=90) for s, v in info.items()}
    for r, sel in flagged:
        pool = [info[s][1] for s in info if ent[r["symbol"]] - timedelta(days=365) <= ent[s] < ent[r["symbol"]]]
        assert len(pool) >= 15 and sel == (info[r["symbol"]][1] <= sorted(pool)[math.ceil(len(pool) / 3) - 1]), r["symbol"]
    tr = S.trades(flagged, segs, btc, "HOLD")
    assert len(tr) == len(flagged) and all(abs(t["net"] - info[t["symbol"]][2] * (1 - 0.016)) < 1e-9 for t in tr)
    assert all(abs(t["btc"] - 1.0 * (1 - 0.008)) < 1e-9 for t in tr)
    out = os.path.join(tmp, name + ".csv"); buf = io.StringIO()
    with redirect_stdout(buf): res = S.report(rows, segs, btc, 1000, out)
    o = buf.getvalue()
    assert "Table 5" in o and len(list(csv.DictReader(open(out)))) == 4 * len(tr)
    assert res[("B", "HOLD")]["verdict"] == "no" and res[("B", "TRAIL")]["verdict"] == "no"     # constant volume trend: every project is "selected"
    if edge:
        assert res[("A", "HOLD")]["verdict"] == "PASS" and res[("A", "TRAIL")]["verdict"] == "PASS", res[("A", "HOLD")]
        assert "Rules passing: A+HOLD, A+TRAIL" in o and "Gate: PASS" in o
        print(o[:2600])
    else:
        assert all(v["verdict"] == "no" for v in res.values()), {k: v["p"] for k, v in res.items() if "p" in v}
        assert "Gate: FAIL" in o
print("OK end-to-end: selection and net multiples match independent numbers; edge world passes on rule A only; null world and the constant trait do not pass")

# ---- 6. lock and empty folder ----
with open(os.path.join(tmp, "edge", "ZUSDT.csv"), "w") as f:
    f.write("date,open,high,low,close,quote_volume\n2025-01-01,1,1,1,1,1\n")
try:
    mb.load_universe(os.path.join(tmp, "edge")); print("LOCK NOT ENFORCED")
except RuntimeError:
    print("OK lock")
ed = os.path.join(tmp, "empty"); os.makedirs(ed); S.main(ed)
