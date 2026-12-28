import pandas as pd
import yfinance as yf

SYMBOL = "^TWII"
MIN_SWING = 0.10  # 反向走勢達 10% 才算一個新波段，可調整


def load_data(symbol):
    df = yf.Ticker(symbol).history(period="max", auto_adjust=False)
    df = df[["High", "Low", "Close"]].dropna()
    df.index = df.index.tz_localize(None)
    return df


def find_pivots(df, min_swing):
    """用日線高低價找轉折：從高點回落達 min_swing 記為高點確認，從低點上漲達 min_swing 記為低點確認。"""
    highs = df["High"].values
    lows = df["Low"].values
    dates = df.index
    pivots = []
    trend = None
    hi_i, lo_i = 0, 0
    for i in range(1, len(df)):
        if highs[i] > highs[hi_i]:
            hi_i = i
        if lows[i] < lows[lo_i]:
            lo_i = i
        if trend is None:
            if lows[i] <= highs[hi_i] * (1 - min_swing):
                pivots.append(("top", dates[hi_i], highs[hi_i]))
                trend = "down"
                lo_i = i
            elif highs[i] >= lows[lo_i] * (1 + min_swing):
                pivots.append(("low", dates[lo_i], lows[lo_i]))
                trend = "up"
                hi_i = i
        elif trend == "down":
            if highs[i] >= lows[lo_i] * (1 + min_swing):
                pivots.append(("low", dates[lo_i], lows[lo_i]))
                trend = "up"
                hi_i = i
        else:
            if lows[i] <= highs[hi_i] * (1 - min_swing):
                pivots.append(("top", dates[hi_i], highs[hi_i]))
                trend = "down"
                lo_i = i
    return pivots


def build_waves(pivots, df):
    rows = []
    n_down = 0
    n_up = 0
    for k in range(len(pivots) - 2):
        a, b, c = pivots[k], pivots[k + 1], pivots[k + 2]
        if not (a[0] == "top" and b[0] == "low" and c[0] == "top"):
            continue
        n_down += 1
        n_up += 1
        top_price, low_price, next_top = a[2], b[2], c[2]
        drop_pct = (low_price - top_price) / top_price * 100
        bounce = (next_top - low_price) / low_price * 100
        recovery = (next_top - low_price) / (top_price - low_price) * 100
        days = len(df.loc[b[1]:c[1]]) - 1
        rows.append({
            "wave": n_down,
            "top_date": a[1].date(),
            "top_price": round(top_price, 2),
            "low_date": b[1].date(),
            "low_price": round(low_price, 2),
            "down_pct": round(drop_pct, 1),
            "up_end_date": c[1].date(),
            "up_end_price": round(next_top, 2),
            "bounce_rate_pct": round(bounce, 1),
            "recovery_rate_pct": round(recovery, 1),
            "bounce_days": days,
        })
    return pd.DataFrame(rows)


def main():
    df = load_data(SYMBOL)
    pivots = find_pivots(df, MIN_SWING)
    waves = build_waves(pivots, df)
    waves.to_csv("twii_waves.csv", index=False, encoding="utf-8-sig")
    print(waves.to_string())
    if len(waves):
        print("\n平均 bounce rate %:", round(waves["bounce_rate_pct"].mean(), 1))
        print("中位數 bounce rate %:", round(waves["bounce_rate_pct"].median(), 1))
        print("平均 recovery rate %:", round(waves["recovery_rate_pct"].mean(), 1))
        print("平均 bounce days:", round(waves["bounce_days"].mean(), 1))


if __name__ == "__main__":
    main()
