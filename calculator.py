"""歷史波段反彈率計算器。"""
import os
import pandas as pd
from common import medians, run_all, table

COLS = ["代號", "名稱", "波", "次數", "B50%", "B75%", "B100%", "R50%", "R75%", "R100%", "備註"]


def select(w, period, start, end):
    """以每一輪的 Top 日期判斷；有填日期就以日期為準。回傳 (波段, 是否只有一輪)"""
    tops = w.groupby("輪次")["起點日"].first()
    years = {"近10年": 10, "近5年": 5, "近1年": 1}
    if start or end:
        if start:
            tops = tops[tops >= pd.to_datetime(start)]
        if end:
            tops = tops[tops <= pd.to_datetime(end)]
    elif period in years:
        tops = tops[tops >= w["終點日"].max() - pd.DateOffset(years=years[period])]
    return w[w["輪次"].isin(tops.index)], len(tops) == 1


def main():
    period = os.getenv("PERIOD") or "全部"
    start, end = os.getenv("START", "").strip(), os.getenv("END", "").strip()
    title, _, results, note = run_all()
    rows = []
    for code, name, _, w in results:
        sel, single = select(w, period, start, end)
        for k, (n, b, r) in medians(sel, tentative=single).items():
            if k == "全部U":
                continue
            flag = "含暫定" if single else ("僅供參考" if n < 10 else "")
            rows.append([code, name, k, n, *(f"{b * p:.1f}" for p in (.5, .75, 1)),
                         *(f"{r * p:.1f}" for p in (.5, .75, 1)), flag])
    when = f"{start or '起'} ～ {end or '今'}" if start or end else period
    body = table(COLS, rows) if rows else "這個段落沒有反彈波。"
    with open("歷史反彈率.md", "w", encoding="utf-8") as f:
        f.write(f"# 歷史波段反彈率計算器：{title}\n\n時間段落：{when}\n\n{body}{note}\n\n單位 %。B100%、R100% 為歷史中位數。\n")
    pd.DataFrame(rows, columns=COLS).to_csv("history_targets.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
