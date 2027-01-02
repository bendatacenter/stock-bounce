"""目前波段下跌反彈進出場追蹤器。"""
import pandas as pd
from common import group, labels, medians, run_all, table, threshold

HEAD = ["波", "日期", "股價", "累積<br>漲跌", "本波<br>漲跌", "漲跌<br>(B/D)%", "R%", "天數",
        "B<br>目標價", "R<br>目標價", "B<br>達標率", "R<br>達標率"]


def pick(stats, wave):
    return stats.get(group(wave)) or stats.get("全部U")


def current(w):
    """本輪：從全部資料的最高 Top 起到現在。"""
    names = labels(w)
    first = next(s for s, v in names.items() if v == "")
    return w[w["段"] >= first].reset_index(drop=True), names


def detail(df, w):
    stats = medians(w) or medians(w, tentative=True)  # 目標用全部歷史
    cur, names = current(w)
    top = cur.loc[0, "Top價"]
    rows = [["Top", f"{cur.loc[0, 'Top日']:%m/%d}", f"{top:,.2f}", "0"] + ["—"] * 8]
    lows = {s: x.loc[x["wave"].str.startswith("D"), "終點價"].min() for s, x in cur.groupby("段")}
    base = None  # 最近一個反彈波：低點、前段跌幅、目標價
    for i, x in cur.iterrows():
        up = x["wave"].startswith("U")
        name = x["wave"]
        if not up and x["終點價"] == lows[x["段"]]:
            name += f"<br>（Btm{names[x['段']]}）"
        if x["轉Top"]:
            name += f"<br>→Top{names.get(x['段'] + 1, str(int(names[x['段']] or 0) + 1))}"
        if x["狀態"] == "暫定":
            name += "<br>（暫定）"
        row = [name, f"{x['終點日']:%m/%d}", f"{x['終點價']:,.2f}",
               f"{x['終點價'] - top:+,.2f}", f"{x['終點價'] - x['起點價']:+,.2f}",
               f"{x['漲跌幅%']:+.1f}", f"{x['recovery%']:.1f}" if up else "—",
               f"{'+' if up else '-'}{int(x['天數'])}"]
        if up:
            low, drop = x["起點價"], cur.loc[i - 1, "起點價"] - cur.loc[i - 1, "終點價"]
            _, b, r = pick(stats, x["wave"])
            bp, rp = low * (1 + b / 100), low + drop * r / 100
            row += [f"{bp:,.2f}<br>{b:.1f}%", f"{rp:,.2f}<br>{r:.1f}%",
                    f"{x['漲跌幅%'] / b:.0%}", f"{x['recovery%'] / r:.0%}"]
            base = (x["wave"], x["起點日"], low, drop, b, r, bp, rp)
            row = [f"**{c}**" for c in row]  # U 波整行加粗
        else:
            row += ["—"] * 4
        rows.append(row)

    body, extra = "", ""
    if base:
        wave, day, low, drop, b, r, bp, rp = base
        rows.append(["本波低點", f"{day:%m/%d}", f"{low:,.2f}", f"{low - top:+,.2f}", "0",
                     "0.0", "0.0", "—", f"{bp:,.2f}", f"{rp:,.2f}", "0%", "0%"])
        last = df.iloc[-1]
        for label, price in (("最近一天最低價", last["Low"]), ("最近一天收盤價", last["Close"])):
            bn, rn = (price / low - 1) * 100, (price - low) / drop * 100
            rows.append([label, f"{last.name:%m/%d}", f"{price:,.2f}", f"{price - top:+,.2f}",
                         f"{price - low:+,.2f}", f"{bn:+.1f}", f"{rn:.1f}", "—",
                         f"{bp:,.2f}", f"{rp:,.2f}", f"{bn / b:.0%}", f"{rn / r:.0%}"])
        if last["Low"] < low:
            extra = f"\n\n**注意：最低價已跌破本波低點 {low:,.2f}。**"
        goals = [[f"{int(p * 100)}%", f"{low * (1 + b * p / 100):,.2f}（B {b * p:.1f}%）",
                  f"{low + drop * r * p / 100:,.2f}（R {r * p:.1f}%）"] for p in (.5, .75, 1)]
        body = f"\n\n## 本波（{wave}）目標點位\n\n" + table(["目標", "依 B", "依 R"], goals)
        stamp = f"資料日：{last.name:%Y-%m-%d}"
    else:
        stamp = "本輪尚無反彈波"
    return f"{stamp}\n\n" + table(HEAD, rows) + extra + body


SUM = ["代號", "名稱", "市場<br>別", "資料<br>日", "收盤", "目前波", "本波<br>低點", "B%", "R%", "B<br>目標價", "R<br>目標價", "B<br>達標率", "R<br>達標率"]


def summary(code, name, df, w, market):
    cur, names = current(w)
    ups = cur.index[cur["wave"].str.startswith("U")]
    stats = medians(w)
    if not len(ups) or not stats:
        return None
    i = ups[-1]
    x = cur.loc[i]
    low, drop = x["起點價"], cur.loc[i - 1, "起點價"] - cur.loc[i - 1, "終點價"]
    _, b, r = pick(stats, x["wave"])
    last = df.iloc[-1]
    bn, rn = (last["Close"] / low - 1) * 100, (last["Close"] - low) / drop * 100
    mark = "（已破低）" if last["Low"] < low else ""
    return (bn / b, [code, name, market, f"{last.name:%m/%d}", f"{last['Close']:,.2f}", f"Top{names[x['段']]} {x['wave']}{mark}",
                     f"{low:,.2f}", f"{bn:.1f}", f"{rn:.1f}", f"{low * (1 + b / 100):,.2f}",
                     f"{low + drop * r / 100:,.2f}", f"{bn / b:.0%}", f"{rn / r:.0%}"])


def main():
    title, many, results, note = run_all()
    if many:
        rows, none = [], []
        for item in results:
            s = summary(*item)
            if s:
                rows.append(s)
            else:
                none.append(item[0])
        body = table(SUM, [r for _, r in sorted(rows, key=lambda t: t[0])])
        if none:
            body += f"\n\n本輪尚無反彈波：{'、'.join(none)}"
    else:
        body = detail(*results[0][2:4]) if results else "沒有資料。"
    with open("進出場追蹤.md", "w", encoding="utf-8") as f:
        f.write(f"# 目前波段下跌反彈進出場追蹤器：{title}\n\n漲跌門檻：{threshold():g}%\n\n{body}{note}\n\n達標率＝實際值 ÷ 歷史中位數。\n")


if __name__ == "__main__":
    main()
