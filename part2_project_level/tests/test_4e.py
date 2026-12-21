import csv, io, math, os, random, sys, tempfile
from contextlib import redirect_stdout
from datetime import date, timedelta
import numpy as np
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import momentum_backtest as mb
import step4e_paper_features as E

D0 = date(2019, 1, 1); DEND = date(2024, 12, 31)
def write(pdir, sym, closes, qv=2e6, end=None):
    with open(os.path.join(pdir, sym + ".csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "open", "high", "low", "close", "quote_volume"])
        d = D0
        for k, p in enumerate(closes):
            if end and d > end: break
            q = qv(d) if callable(qv) else qv
            w.writerow([d.isoformat(), p, p, p, p, q]); d += timedelta(days=1)
ND = (DEND - D0).days + 1

# ---------- trait functions vs numpy/scipy
rng = np.random.default_rng(1)
tmp = tempfile.mkdtemp(); pdir = os.path.join(tmp, "p"); os.makedirs(pdir)
btc = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, ND)))
coin = 10 * np.exp(np.cumsum(0.8 * np.diff(np.concatenate([[0], np.log(btc)])) + rng.normal(0.001, 0.05, ND)))
qvv = rng.uniform(1e6, 5e6, ND)
write(pdir, "BTCUSDT", list(btc), 1e9)
write(pdir, "XUSDT", list(coin), lambda d: float(qvv[(d - D0).days]))
segs = mb.load_universe(pdir)
seg = segs["XUSDT#0"]; bt = {o: v for o, v in zip(segs["BTCUSDT#0"]["ords"], segs["BTCUSDT#0"]["close"])}
i = seg["idx"][date(2021, 7, 1).toordinal()]
f = E.traits(seg, i, bt)
c = np.array(seg["close"]); q = np.array(seg["qv"])
lr = np.diff(np.log(c))                      # lr[k-1] = return on day k
r30 = lr[i - 30: i]                           # days i-29..i
assert abs(f["log_price"] - math.log10(c[i])) < 1e-12
assert abs(f["skew_30"] - stats.skew(r30, bias=True)) < 1e-9, (f["skew_30"], stats.skew(r30))
assert abs(f["kurt_30"] - stats.kurtosis(r30, fisher=True, bias=True)) < 1e-9
assert abs(f["max_30"] - (np.exp(r30).max() - 1)) < 1e-12
am = np.mean(np.abs(r30) / q[i - 29: i + 1]) * 1e6
assert abs(f["illiq"] - math.log10(am)) < 1e-9
rb = np.diff(np.log(np.array([bt[o] for o in seg["ords"]])))[i - 90: i]
rc = lr[i - 90: i]
slope, icpt = np.polyfit(rb, rc, 1)
assert abs(f["alpha_90"] - icpt) < 1e-9, (f["alpha_90"], icpt)
print("OK six traits match numpy/scipy")

# short history: no alpha, no moments
i2 = seg["idx"][seg["ords"][0] + 40]
f2 = E.traits(seg, i2, bt)
assert f2["alpha_90"] is None and f2["skew_30"] is not None and f2["log_price"] is not None
i3 = 10; f3 = E.traits(seg, i3, bt)
assert f3["skew_30"] is None and f3["illiq"] is None and f3["max_30"] is None
print("OK missing history gives None")

# ---------- outcomes
s = date(2021, 7, 1).toordinal(); i = seg["idx"][s]
assert abs(E.outcome(seg, i, s, 30) - seg["close"][seg["idx"][s + 30]] / seg["close"][i]) < 1e-12
assert abs(E.outcome(seg, i, s, 365) - seg["close"][seg["idx"][s + 365]] / seg["close"][i]) < 1e-12
write(pdir, "DUSDT", [10.0] * ND, end=date(2021, 9, 1))
segs = mb.load_universe(pdir); dd = segs["DUSDT#0"]; i = dd["idx"][s]
assert abs(E.outcome(dd, i, s, 365) - 0.7) < 1e-12                       # stopped trading: last close less 30%
assert abs(E.outcome(dd, i, s, 30) - 1.0) < 1e-12                        # still trading at +30 days
s2 = date(2021, 8, 20).toordinal(); i = dd["idx"][s2]
assert abs(E.outcome(dd, i, s2, 30) - 0.7) < 1e-12                       # stops before +30 days
print("OK outcomes and dead-coin haircut")

# ---------- pipeline: a world where the 30-day outcome depends on price level, and one where it is random
def world(kind, seed):
    r = random.Random(seed)
    pdir = tempfile.mkdtemp()
    write(pdir, "BTCUSDT", [100.0] * ND, 1e9)
    for k in range(40):
        P = 10 ** (0.2 + k * 0.25)                               # price level ranks never change
        g = -0.0005 * (k - 20) / 20 if kind == "price" else r.choice([-1, 1]) * 0.0004   # daily drift
        if kind == "price":
            closes = [P * math.exp(g * t + 0.005 * math.sin(t * (k + 1))) for t in range(ND)]
        else:
            lw = np.cumsum(np.random.default_rng(seed * 1000 + k).normal(0, 0.03, ND))
            closes = [P * math.exp(x) for x in lw]
        write(pdir, f"C{k:02d}USDT", closes)
    return pdir
for kind in ("price", "random"):
    pd_ = world(kind, 3)
    segs = mb.load_universe(pd_)
    rows = E.collect(segs)
    buf = io.StringIO()
    with redirect_stdout(buf): res = E.report(rows, os.path.join(pd_, "obs.csv"))
    j = res[("log_price", "LIQUID", "r30")]
    if kind == "price":
        assert j["verdict"] == "PASS" and j["side"] == "Q1" and j["spread_a"] < 0 and j["spread_b"] < 0, j
        assert res[("log_price", "BROAD", "r30")]["verdict"] == "PASS"
        assert "Gate: PASS" in buf.getvalue()
    else:
        assert j["verdict"] == "no", j
        assert "Gate: FAIL" in buf.getvalue() or "Gate: PASS" in buf.getvalue()
    print("OK world", kind, "->", j["verdict"], {k: (round(v, 3) if isinstance(v, float) else v) for k, v in j.items() if k in ("t_a", "t_b", "t_lb", "side")})
print(buf.getvalue()[:1200])

# naive check of one spread
pd_ = world("price", 3); segs = mb.load_universe(pd_); rows = E.collect(segs)
mo = E.monthly([r for r in rows if r["vol"] >= 1e6], "log_price", "r30")
s0 = sorted(mo)[5]
rs = sorted([r for r in rows if r["snap"] == s0], key=lambda r: (r["log_price"], r["segment"]))
n = len(rs); q1 = [r["r30"] for p_, r in enumerate(rs) if p_ * 5 // n == 0]; q5 = [r["r30"] for p_, r in enumerate(rs) if p_ * 5 // n == 4]
assert n == 41 and len(q1) == 9 and len(q5) == 8 and abs(mo[s0][0] - sum(q1) / len(q1)) < 1e-12 and abs(mo[s0][4] - sum(q5) / len(q5)) < 1e-12
print("OK quintile means vs naive")

# lock + empty
open(os.path.join(pd_, "ZUSDT.csv"), "w").write("date,open,high,low,close,quote_volume\n2025-01-01,1,1,1,1,1\n")
try: mb.load_universe(pd_); print("LOCK NOT ENFORCED")
except RuntimeError: print("OK lock")
ed = tempfile.mkdtemp(); E.main(ed)
