"""讀 twii_waves.csv，算保守目標與提醒線，輸出 twii_targets.csv。"""
import csv, re, statistics, sys

def num(s):
    try:
        return float(str(s).replace("%", "").replace(",", "").strip())
    except ValueError:
        return None

def find(headers, keys, skip=()):
    for h in headers:
        low = h.lower()
        if any(k in low for k in keys) and not any(k in low for k in skip):
            return h
    return None

def p25(values):
    # 約四分之三的反彈達得到的幅度
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=4, method="inclusive")[0]

with open("twii_waves.csv", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
if not rows:
    sys.exit("twii_waves.csv 沒有資料")

headers = list(rows[0].keys())
label = re.compile(r"^U\d+$", re.I)
wave = next((h for h in headers
             if any(label.match((r[h] or "").strip()) for r in rows)), None)
bounce = find(headers, ["bounce", "反彈率", "反彈%", "反彈幅"], ["day", "天"])
recov = find(headers, ["recover", "收復"])
days = find(headers, ["days", "天數", "bounce_day"])
if not wave or not bounce:
    sys.exit("找不到波段欄或 bounce 欄，請把這行貼給 Claude：" + ",".join(headers))

# 最後一列若是 up 波，可能還沒走完，不列入
done = rows[:-1] if label.match((rows[-1][wave] or "").strip()) else rows
ups = [r for r in done if label.match((r[wave] or "").strip())]
if not ups:
    sys.exit("沒有已完成的 up 波")

names = sorted({r[wave].strip().upper() for r in ups}, key=lambda s: int(s[1:]))
groups = [(n, [r for r in ups if r[wave].strip().upper() == n]) for n in names]
groups.append(("全部up", ups))

def col(items, key):
    return [v for v in (num(r[key]) for r in items) if v is not None] if key else []

out = []
for name, items in groups:
    b, rc, d = col(items, bounce), col(items, recov), col(items, days)
    if not b:
        continue
    med, safe = statistics.median(b), p25(b)
    out.append({
        "波": name,
        "樣本數": len(b),
        "bounce提醒(中位數一半)": round(med / 2, 2),
        "bounce保守目標": round(safe, 2),
        "bounce一般值(中位數)": round(med, 2),
        "recovery保守目標": round(p25(rc), 2) if rc else "",
        "反彈天數中位數": statistics.median(d) if d else "",
        "備註": "；".join(x for x in [
            "樣本少，僅供參考" if len(b) < 10 else "",
            "保守目標比提醒線先到" if safe < med / 2 else ""] if x),
    })

if not out:
    sys.exit("bounce 欄沒有數字")
with open("twii_targets.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for r in out:
    print(r)
