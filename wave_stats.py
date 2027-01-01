import pandas as pd
import yfinance as yf

SYMBOL = "^TWii"
MIN_SWING = 0.05  # 反向走 5% 才算確認轉折


def load_data(symbol):
    df = yf.Ticker(symbol).history(period="max", auto_adjust=False)
    df = df[["High", "Low", "Close"]].dropna()
    df.index = df.index.tz_localize(None)
    return df


def find_points(df, s):
    """回傳轉折點 (類型, 位置, 價格, 是否已確認)"""
    h, l = df["High"].values, df["Low"].values
    pts, trend, hi, lo = [], None, 0, 0
    for i in range(1, len(df)):
        if trend != "down" and h[i] > h[hi]:
            hi = i
        if trend != "up" and l[i] < l[lo]:
            lo = i
        if trend != "down" and i > hi and l[i] <= h[hi] * (1 - s):
            pts.append(("high", hi, h[hi], True))
            trend, lo = "down", hi + 1 + l[hi + 1:i + 1].argmin()
        elif trend != "up" and i > lo and h[i] >= l[lo] * (1 + s):
            pts.append(("low", lo, l[lo], True))
            trend, hi = "up", lo + 1 + h[lo + 1:i + 1].argmax()

    # 尚未確認的最後幾段（進行中）
    if pts:
        kind, i = ("low", lo) if trend == "down" else ("high", hi)
        for _ in range(3):
            price = l[i] if kind == "low" else h[i]
            pts.append((kind, i, price, False))
            if i + 1 >= len(df):
                break
            if kind == "low":
                kind, i = "high", i + 1 + h[i + 1:].argmax()
            else:
                kind, i = "low", i + 1 + l[i + 1:].argmin()
    return pts


def build_waves(pts, df):
    rows, cycle, n, top, prev_drop = [], 0, 0, None, None
    for a, b in zip(pts, pts[1:]):
        if a[0] == "high":  # 下跌段
            if top is None or a[2] > top:
                top, cycle, n = a[2], cycle + 1, 0
            n += 1
            wave, prev_drop, rec, note = f"D{n}", a[2] - b[2], None, ""
        else:  # 反彈段
            if top is None:
                continue
            wave = f"U{n}"
            rec = round((b[2] - a[2]) / prev_drop * 100, 1)
            note = "突破Top" if b[2] > top else ""
        rows.append({
            "輪次": cycle,
            "wave": wave,
            "起點日": df.index[a[1]].date(),
            "起點價": round(float(a[2]), 2),
            "終點日": df.index[b[1]].date(),
            "終點價": round(float(b[2]), 2),
            "漲跌幅%": round(float(b[2] / a[2] - 1) * 100, 1),
            "天數": int(b[1] - a[1]),
            "recovery%": rec,
            "狀態": "確認" if b[3] else "暫定",
            "備註": note,
        })
    return pd.DataFrame(rows)


def main():
    df = load_data(SYMBOL)
    waves = build_waves(find_points(df, MIN_SWING), df)
    waves.to_csv("TWii_waves.csv", index=False, encoding="utf-8-sig")
    print(waves.tail(20).to_string())
    done = waves[waves["狀態"] == "確認"].copy()
    done["波"] = done["wave"].map(lambda x: x if int(x[1:]) <= 4 else x[0] + "5以上")
    g = done.groupby("波")
    summary = pd.DataFrame({
        "次數": g.size(),
        "漲跌幅中位數%": g["漲跌幅%"].median(),
        "天數中位數": g["天數"].median(),
        "recovery中位數%": g["recovery%"].median(),
        "突破Top比例%": g["備註"].apply(lambda s: round((s == "突破Top").mean() * 100, 1)),
    })
    summary.to_csv("twii_summary.csv", encoding="utf-8-sig")

if __name__ == "__main__":
    main()
