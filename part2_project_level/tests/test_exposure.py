import csv, io, os, random, sys, tempfile
from contextlib import redirect_stdout
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import exposure_report as X

k = (1 - 0.008) ** 2
tmp = tempfile.mkdtemp(); path = os.path.join(tmp, "pos.csv")
with open(path, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["entry_date", "symbol", "kind", "raw_multiple"])
    for y in (2020, 2022):
        for m in range(1, 13):
            d = date(y, m, 1).isoformat()
            w.writerow([d, "BIGUSDT", "expiry", 25.0]); w.writerow([d, "DEADUSDT", "stopped", 0.5])
            for i in range(18): w.writerow([d, f"C{i:02d}USDT", "expiry", 1.0])

by = X.load_positions(path)
v = dict(by[date(2020, 1, 1)])
assert abs(v["BIGUSDT"] - 25 * k) < 1e-12 and abs(v["DEADUSDT"] - 0.5 * 0.7 * k) < 1e-12 and abs(v["C00USDT"] - k) < 1e-12
print("OK haircut and cost")

g = X.groups(by)
assert len(g["ALL"]) == 24 and len(g["A (starts 2020-2021)"]) == 12 and len(g["B (starts 2022-2023)"]) == 12
d10 = X.draw_baskets(g["ALL"], 10, 20000, random.Random(1))
p = sum(1 for _, c, _ in d10 if c >= 1) / len(d10)
exp_mean = (25 * k + 0.35 * k + 18 * k) / 20
mean = sum(m for m, _, _ in d10) / len(d10)
assert abs(p - 0.5) < 0.015, p
assert abs(mean - exp_mean) < 0.05, (mean, exp_mean)
assert X.draw_baskets(g["ALL"], 50, 100, random.Random(1)) == []
assert all(b >= 0.3 for _, _, b in d10)
# conditional medians: with the big coin the basket is >= (25k+9*0.98..)/10 ~ 3.4; without it < 1
hit = [m for m, c, _ in d10 if c >= 1]; miss = [m for m, c, _ in d10 if c < 1]
assert min(hit) > 3.0 and max(miss) < 1.0
print("OK basket draws: chance of the big coin", round(p, 3), "mean", round(mean, 3), "expected", round(exp_mean, 3))

assert X.pctile(list(range(1, 102)), .5) == 51 and X.pctile(list(range(1, 102)), .05) == 6 and X.pctile([3, 1, 2], 1.0) == 3
f, gr = X.kelly([2.0, 0.5] * 100)
assert abs(f - 0.5) < 1e-12, f
f2, _ = X.kelly([1.2] * 10); assert f2 == 1.0
f3, _ = X.kelly([0.9] * 10); assert f3 == 0.0
print("OK percentiles and growth-optimal share")

ps = X.path_sim([4.0], 0.5, 3, 5, random.Random(1))
assert all(abs(c - 2.5 ** 3) < 1e-12 and w == 0 and b == 3 for c, w, b in ps)
ps = X.path_sim([2.0], 0.5, 3, 5, random.Random(1))
assert all(abs(c - 1.5 ** 3) < 1e-12 and w == 0 and b == 0 for c, w, b in ps)
ps = X.path_sim([0.5], 1.0, 3, 5, random.Random(1))
assert all(abs(c - 0.125) < 1e-12 and abs(w + 0.875) < 1e-12 and b == 0 for c, w, b in ps)
print("OK path simulation")

buf = io.StringIO()
with redirect_stdout(buf): X.report(path, trials=3000, paths=500)
out = buf.getvalue()
assert "Table 6" in out and "not enough coins in a month" in out
assert "| 2020 | 240 |" in out and "5.0%" in out                    # 1 of 20 positions is 20x or more
print(out[:1800])
X.main(os.path.join(tmp, "missing.csv"))
