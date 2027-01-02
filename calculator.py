"""歷史波段反彈率計算器。"""
import os
import pandas as pd
from common import labels, big_waves, medians, run_all, span, table, threshold

COLS = ["代號", "名稱", "波", "樣本數", "B100%", "恢復率<br>R100%", "備註"]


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


def wave_stats_table(waves):
    """依下跌幅度分類，右邊接之後的反彈（只算已走完的大波段）"""
    done = pd.DataFrame([d for d in waves if d["up"] is not None])
    if not len(done):
        return ""
    def line(name, x):
        return [name, len(x), f"{x['跌'].mean():.1f}", f"{x['跌天'].mean():.0f}",
                f"{x['B'].mean():.1f}", f"{x['R'].mean():.1f}", f"{x['漲天'].mean():.0f}"]
    edges = [0, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100]
    rows = []
    for lo, hi in zip(edges, edges[1:]):
        x = done[(-done["跌"] >= lo) & (-done["跌"] < hi)]
        if len(x):
            rows.append(line(f"{lo}～{hi}%", x))
    rows.append(line("合計／平均", done))
    head = ["下跌<br>幅度", "次數", "平均<br>跌幅%", "平均<br>跌天", "反彈<br>B%", "恢復率<br>R%", "平均<br>漲天"]
    return "\n\n## 大波段：下跌後的反彈\n\n" + table(head, rows)


def main():
    period = os.getenv("PERIOD") or "全部"
    start, end = os.getenv("START", "").strip(), os.getenv("END", "").strip()
    title, _, results, note = run_all()
    rows, tops, waves, firsts, lasts = [], "", [], [], []
    for code, name, _, w, _ in results:
        sel, single = select(w, period, start, end)
        firsts.append(w["Top日"].min())
        lasts.append(w["終點日"].max())
        waves += big_waves(sel) if len(sel) else []
        if len(results) == 1 and len(sel):
            tops = top_table(sel)
        for k, (n, b, r) in medians(sel, tentative=single).items():
            if k == "全部U":
                continue
            flag = "含暫定" if single else ("僅供參考" if n < 10 else "")
            rows.append([code, name, k, n, f"{b:.1f}",
                         f"{r:.1f}", flag])
    when = span(period, start, end, min(firsts), max(lasts)) if results else period
    tops = wave_stats_table(waves) + tops
    body = table(COLS, rows) if rows else "這個段落沒有反彈波。"
    with open("歷史反彈率.md", "w", encoding="utf-8") as f:
        f.write(f"# 歷史波段反彈率計算器：{title}\n\n時間段落：{when}｜漲跌門檻：{threshold():g}%\n\n{body}{note}\n\n單位 %。B100%、R100% 為歷史中位數。{tops}\n")
    pd.DataFrame(rows, columns=COLS).to_csv("history_targets.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
