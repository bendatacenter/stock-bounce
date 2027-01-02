"""歷史波段反彈率計算器。"""
import os
import pandas as pd
from common import labels, medians, run_all, table, threshold

COLS = ["代號", "名稱", "波", "樣本數", "B50%", "B75%", "B100%", "恢復率<br>R50%", "恢復率<br>R75%", "恢復率<br>R100%", "備註"]


def select(w, period, start, end):
    """以每一段的 Top 日期判斷；有填日期就以日期為準。回傳 (波段, 是否只有一段)"""
    tops = w.groupby("段")["Top日"].first()
    years = {"近10年": 10, "近5年": 5, "近3年": 3, "近2年": 2, "近1年": 1}
    if start or end:
        if start:
            tops = tops[tops >= pd.to_datetime(start)]
        if end:
            tops = tops[tops <= pd.to_datetime(end)]
    elif period in years:
        tops = tops[tops >= w["終點日"].max() - pd.DateOffset(years=years[period])]
    return w[w["段"].isin(tops.index)], len(tops) == 1


def top_table(w):
    names, rows = labels(w), []
    for s, x in w.groupby("段"):
        d = x[x["wave"].str.startswith("D")]
        low = d.loc[d["終點價"].idxmin()]
        rows.append(["Top" + names[s], f"{x['Top日'].iloc[0]:%Y-%m-%d}", f"{x['Top價'].iloc[0]:,.2f}",
                     "Btm" + names[s], f"{low['終點日']:%Y-%m-%d}", f"{low['終點價']:,.2f}"])
    return "\n\n## Top／Btm\n\n" + table(["Top", "Top日期", "Top股價", "Btm", "Btm日期", "Btm股價"], rows)


def main():
    period = os.getenv("PERIOD") or "全部"
    start, end = os.getenv("START", "").strip(), os.getenv("END", "").strip()
    title, _, results, note = run_all()
    rows, tops = [], ""
    for code, name, _, w, _ in results:
        sel, single = select(w, period, start, end)
        if len(results) == 1 and len(sel):
            tops = top_table(sel)
        for k, (n, b, r) in medians(sel, tentative=single).items():
            if k == "全部U":
                continue
            flag = "含暫定" if single else ("僅供參考" if n < 10 else "")
            rows.append([code, name, k, n, *(f"{b * p:.1f}" for p in (.5, .75, 1)),
                         *(f"{r * p:.1f}" for p in (.5, .75, 1)), flag])
    when = f"{start or '起'} ～ {end or '今'}" if start or end else period
    body = table(COLS, rows) if rows else "這個段落沒有反彈波。"
    with open("歷史反彈率.md", "w", encoding="utf-8") as f:
        f.write(f"# 歷史波段反彈率計算器：{title}\n\n時間段落：{when}｜漲跌門檻：{threshold():g}%\n\n{body}{note}\n\n單位 %。B100%、R100% 為歷史中位數。{tops}\n")
    pd.DataFrame(rows, columns=COLS).to_csv("history_targets.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
