import csv, io, os, sys, tempfile
from contextlib import redirect_stdout
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import momentum_backtest as mb
import step6_winner_rates as S

tmp = tempfile.mkdtemp(); pdir = os.path.join(tmp, "p"); os.makedirs(pdir)
DEND = date(2024, 12, 31)
def write(sym, start, price, qv=2e6, end=DEND, skip=()):
    with open(os.path.join(pdir, sym + ".csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "open", "high", "low", "close", "quote_volume"])
        d = start
        while d <= end:
            if (d - start).days not in skip:
                p = price((d - start).days)
                w.writerow([d.isoformat(), p, p, p, p, qv])
            d += timedelta(days=1)
def wpath(t): return 10 if t < 100 else (30 if t < 110 else 12)
L0 = date(2020, 3, 1)
write("BTCUSDT", date(2017, 8, 17), lambda t: 100, 1e9)               # archive start: left out
write("WUSDT", L0, wpath)
write("QUSDT", L0, wpath, qv=5e5)                                     # same path, not liquid
write("LUSDT", L0, lambda t: 10, end=L0 + timedelta(days=200))        # dies after 200 days
write("GUSDT", L0, wpath, skip=(90,))                                 # entry day missing: next day is used
write("LATEUSDT", date(2024, 6, 1), lambda t: 10)                     # window would end after 2024-12-31
segs = mb.load_universe(pdir)
rows, n, left = S.collect(segs)
assert n == 5 and left == 1, (n, left)
get = lambda sym, age: [r for r in rows if r["symbol"] == sym and r["age"] == age]
w90 = get("WUSDT", 90)[0]
assert abs(w90["peak"] - 3.0) < 1e-12 and w90["days_peak"] == 10 and w90["d1.5"] == 10 and w90["d2"] == 10 and w90["d3"] == 10 and w90["d5"] is None
assert abs(w90["end"] - 1.2) < 1e-12 and not w90["dead"] and w90["liquid"] and w90["entry"] == L0 + timedelta(days=90)
w7 = get("WUSDT", 7)[0]; assert abs(w7["peak"] - 3.0) < 1e-12 and w7["d3"] == 93 and w7["days_peak"] == 93
w365 = get("WUSDT", 365)[0]; assert w365["peak"] == 1.0 and w365["days_peak"] == 0 and abs(w365["end"] - 1.0) < 1e-12
assert not get("QUSDT", 90)[0]["liquid"]
l7, l90 = get("LUSDT", 7)[0], get("LUSDT", 90)[0]
assert l7["dead"] and l7["peak"] == 1.0 and l90["dead"] and not get("LUSDT", 365)
g90 = get("GUSDT", 90)[0]; assert g90["entry"] == L0 + timedelta(days=91) and abs(g90["peak"] - 3.0) < 1e-12
assert not get("LATEUSDT", 7) and not get("BTCUSDT", 90)
print("OK entry day, peak, days to levels, end, dead flag, liquid flag, window cutoff, left-out start")

# shares and report
sub = [r for r in rows if r["age"] == 90]
assert S.share(sub, 3.0) == 3 / 4 and S.share(sub, 5.0) == 0.0          # W, Q, G reach 3x; L does not
buf = io.StringIO(); out_path = os.path.join(tmp, "o.csv")
with redirect_stdout(buf): S.report(rows, n, left, out_path)
o = buf.getvalue()
assert "Table 6" in o and "| 90 days | All | 4 |" in o and "| 90 days | Liquid at entry | 3 |" in o, o[:1500]
r = list(csv.DictReader(open(out_path))); assert len(r) == len(rows)
print(o[:1500])
# lock + empty
with open(os.path.join(pdir, "ZUSDT.csv"), "w") as f: f.write("date,open,high,low,close,quote_volume\n2025-01-01,1,1,1,1,1\n")
try: mb.load_universe(pdir); print("LOCK NOT ENFORCED")
except RuntimeError: print("OK lock")
ed = os.path.join(tmp, "e"); os.makedirs(ed); S.main(ed)
