"""歷史波段反彈率計算器：讀 TWii_waves.csv，依時間段落算 B/R 目標。"""
import os
import pandas as pd

COLS = ["波", "次數", "B50%", "B75%", "B100%", "R50%", "R75%", "R100%", "備註"]


def group(wave):
    n = int(wave[1:])
    return f"U{n}" if n <= 4 else "U5以上"


def load_waves():
    w = pd.read_csv("TWii_waves.csv", encoding="utf-8-sig")
    for c in ("起點日", "終點日"):
        w[c] = pd.to_datetime(w[c])
    return w


def select(w, period, start="", end=""):
    """以每一輪的 Top 日期判斷，整輪一起算。"""
    tops = w.groupby("輪次")["起點日"].first()
    last = w["終點日"].max()
    years = {"近10年": 10, "近5年": 5, "近1年": 1}
    if period in years:
        tops = tops[tops >= last - pd.DateOffset(years=years[period])]
    elif period == "自訂起訖日期":
        if start:
            tops = tops[tops >= pd.to_datetime(start)]
        if end:
            tops = tops[tops <= pd.to_datetime(end)]
    elif period == "波段":  # 開始日填 Top 日期；取該日（含）之前最近的一輪
        if not start:
            raise SystemExit("選「波段」時請在開始日填 Top 日期")
        tops = tops[tops <= pd.to_datetime(start)].tail(1)
    return w[w["輪次"].isin(tops.index)]


def medians(w):
    u = w[(w["狀態"] == "確認") & w["wave"].str.startswith("U")]
    out = {}
    for name in ["U1", "U2", "U3", "U4", "U5以上"]:
        x = u[u["wave"].map(group) == name]
        if len(x):
            out[name] = (len(x), x["漲跌幅%"].median(), x["recovery%"].median())
    return out


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def main():
    period = os.getenv("PERIOD") or "全部"
    start, end = os.getenv("START", ""), os.getenv("END", "")
    w = select(load_waves(), period, start, end)
    rows = [[k, n, *(f"{b * p:.1f}" for p in (.5, .75, 1)),
             *(f"{r * p:.1f}" for p in (.5, .75, 1)),
             "僅供參考" if n < 10 else ""]
            for k, (n, b, r) in medians(w).items()]
    title = f"時間段落：{period} {start} {end}".strip()
    if rows:
        tops = w.groupby("輪次")["起點日"].first()
        title += f"（Top 日期 {tops.min():%Y-%m-%d} ～ {tops.max():%Y-%m-%d}，{len(tops)} 輪）"
    body = table(COLS, rows) if rows else "這個段落沒有已完成的反彈波。"
    with open("歷史反彈率.md", "w", encoding="utf-8") as f:
        f.write(f"# 歷史波段反彈率計算器（加權指數）\n\n{title}\n\n{body}\n\n單位 %。B100%、R100% 為歷史中位數。\n")
    pd.DataFrame(rows, columns=COLS).to_csv("history_targets.csv", index=False, encoding="utf-8-sig")
    print(body)


if __name__ == "__main__":
    main()
