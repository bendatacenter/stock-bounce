"""目前波段下跌反彈進出場追蹤器。"""
import os
import pandas as pd
from calculator import select
from common import big_waves, group, labels, medians, run_all, span, table, threshold

HEAD = ["波", "日期", "股價", "累積<br>漲跌", "本波<br>漲跌", "漲跌<br>(B/D)%", "恢復率<br>R%", "天數",
        "B<br>目標價", "R<br>目標價", "B<br>達標率", "R<br>達標率"]


def pick(stats, wave):
    return stats.get(group(wave)) or stats.get("全部U")


def current(w):
    """本輪：從全部資料的最高 Top 起到現在。"""
    names = labels(w)
    first = next(s for s, v in names.items() if v == "")
    return w[w["段"] >= first].reset_index(drop=True), names


def choose(full):
    """追蹤器自己的期間：回傳 (所選波段, 目標用統計, 是否含最新一段, 表頭文字)"""
    period = os.getenv("T_PERIOD") or "全部"
    start, end = os.getenv("T_START", "").strip(), os.getenv("T_END", "").strip()
    sel, single = select(full, period, start, end)
    when = span(period, start, end, full["Top日"].min(), full["終點日"].max())
    if not len(sel):
        return sel, {}, False, when
    stats = medians(sel, tentative=single) or medians(sel, tentative=True)
    return sel, stats, sel["段"].max() == full["段"].max(), when


def top_btm(df, sel, latest):
    """Top／Btm 大波段，欄位同走勢表；目標用所選期間已走完反彈的平均數"""
    done = [d for d in big_waves(sel) if d["up"] is not None]
    cur, names = current(sel)
    waves = big_waves(cur)
    if done:
        bs, rs = pd.Series([d["B"] for d in done]), pd.Series([d["R"] for d in done])
        b, r = bs.mean(), rs.mean()
        note = f"目標用 {len(done)} 次反彈平均：B {b:.1f}%（中位數 {bs.median():.1f}%）、R {r:.1f}%（中位數 {rs.median():.1f}%）"
    else:
        b = r = None
        note = "沒有已走完的大反彈，無法算目標。"
    top = waves[0]["top"]
    rows = [["Top" + names[waves[0]["段"]], f"{waves[0]['top日']:%y/%m/%d}", f"{top:,.2f}", "0"] + ["—"] * 8]
    for i, d in enumerate(waves):
        n = names[d["段"]]
        rows.append(["Btm" + n, f"{d['low日']:%y/%m/%d}", f"{d['low']:,.2f}", f"{d['low'] - top:+,.2f}",
                     f"{d['low'] - d['top']:+,.2f}", f"{d['跌']:+.1f}", "—", f"-{d['跌天']}"] + ["—"] * 4)
        if d["up"] is not None:
            name = "Top" + (names[waves[i + 1]["段"]] if i + 1 < len(waves) else str(int(n or 0) + 1))
            day, hi, days = d["up日"], d["up"], f"+{d['漲天']}"
        else:
            after = df.loc[d["low日"]:]
            if not latest or len(after) < 2:
                continue
            after = after.iloc[1:]
            name, day, hi, days = "反彈暫", after["High"].idxmax(), after["High"].max(), f"+{len(df.loc[d['low日']:after['High'].idxmax()]) - 1}"
        drop = d["top"] - d["low"]
        bn, rn = (hi / d["low"] - 1) * 100, (hi - d["low"]) / drop * 100
        goal = ["—"] * 4
        if b:
            goal = [f"{d['low'] * (1 + b / 100):,.2f}<br>{b:.1f}%", f"{d['low'] + drop * r / 100:,.2f}<br>{r:.1f}%",
                    f"{bn / b:.0%}", f"{rn / r:.0%}"]
        rows.append([name, f"{day:%y/%m/%d}", f"{hi:,.2f}", f"{hi - top:+,.2f}", f"{hi - d['low']:+,.2f}",
                     f"{bn:+.1f}", f"{rn:.1f}", days] + goal)
    return f"\n\n## 統計：Top／Btm\n\n{note}\n\n" + table(HEAD, rows)


def detail(df, full):
    w, stats, latest, when = choose(full)
    if not len(w):
        return f"期間：{when}\n\n這個期間沒有波段。"
    counts = "、".join(f"{k} {v[0]}次" for k, v in stats.items())
    info = f"期間：{when}｜樣本數：{counts}"
    if not latest:
        info += "\n\n所選期間不含最新一段，不列近日價格。"
    cur, names = current(w)
    top = cur.loc[0, "Top價"]
    rows = [["Top", f"{cur.loc[0, 'Top日']:%y/%m/%d}", f"{top:,.2f}", "0"] + ["—"] * 8]
    lows = {s: x.loc[x["wave"].str.startswith("D"), "終點價"].min() for s, x in cur.groupby("段")}
    base = None  # 最近一個反彈波：低點、前段跌幅、目標價
    for i, x in cur.iterrows():
        up = x["wave"].startswith("U")
        name = x["wave"]
        if not up and x["終點價"] == lows[x["段"]]:
            name += "(B)"
        if x["轉Top"]:
            name += "(T)"
        if x["狀態"] == "暫定":
            name += "暫"
        row = [name, f"{x['終點日']:%y/%m/%d}", f"{x['終點價']:,.2f}",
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
        rows.append(["本波低點", f"{day:%y/%m/%d}", f"{low:,.2f}", f"{low - top:+,.2f}", "0",
                     "0.0", "0.0", "—", f"{bp:,.2f}", f"{rp:,.2f}", "0%", "0%"])
        last = df.iloc[-1]
        for label, price in ((("近日最低價", last["Low"]), ("今日收盤價", last["Close"])) if latest else ()):
            bn, rn = (price / low - 1) * 100, (price - low) / drop * 100
            rows.append([label, f"{last.name:%y/%m/%d}", f"{price:,.2f}", f"{price - top:+,.2f}",
                         f"{price - low:+,.2f}", f"{bn:+.1f}", f"{rn:.1f}", "—",
                         f"{bp:,.2f}", f"{rp:,.2f}", f"{bn / b:.0%}", f"{rn / r:.0%}"])
        if latest and last["Low"] < low:
            extra = f"\n\n**注意：最低價已跌破本波低點 {low:,.2f}。**"
        stamp = f"資料日：{last.name:%Y-%m-%d}"
    else:
        stamp = "本輪尚無反彈波"
    return f"{info}\n\n{stamp}\n\n" + table(HEAD, rows) + extra + top_btm(df, w, latest)


SUM = ["代號", "名稱", "市場<br>別", "資料<br>日", "收盤", "目前波", "本波<br>低點", "B%", "恢復率<br>R%", "B<br>目標價", "R<br>目標價", "B<br>達標率", "R<br>達標率", "樣本<br>數"]


def summary(code, name, df, full, market):
    w, stats, latest, _ = choose(full)
    if not latest:
        return None
    cur, names = current(w)
    ups = cur.index[cur["wave"].str.startswith("U")]
    if not len(ups) or not stats:
        return None
    i = ups[-1]
    x = cur.loc[i]
    low, drop = x["起點價"], cur.loc[i - 1, "起點價"] - cur.loc[i - 1, "終點價"]
    count, b, r = pick(stats, x["wave"])
    last = df.iloc[-1]
    bn, rn = (last["Close"] / low - 1) * 100, (last["Close"] - low) / drop * 100
    mark = "（已破低）" if last["Low"] < low else ""
    return (bn / b, [code, name, market, f"{last.name:%m/%d}", f"{last['Close']:,.2f}", f"Top{names[x['段']]} {x['wave']}{mark}",
                     f"{low:,.2f}", f"{bn:.1f}", f"{rn:.1f}", f"{low * (1 + b / 100):,.2f}",
                     f"{low + drop * r / 100:,.2f}", f"{bn / b:.0%}", f"{rn / r:.0%}", count])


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
        when = os.getenv("T_PERIOD") or "全部"
        first = min((x[3]["Top日"].min() for x in results), default=pd.Timestamp.today())
        last = max((x[2].index[-1] for x in results), default=pd.Timestamp.today())
        s0, e0 = os.getenv("T_START", "").strip(), os.getenv("T_END", "").strip()
        when = span(when, s0, e0, first, last)
        body = f"期間：{when}\n\n" + table(SUM, [r for _, r in sorted(rows, key=lambda t: t[0])])
        if none:
            body += f"\n\n所選期間內沒有可比的反彈波：{'、'.join(none)}"
    else:
        body = detail(*results[0][2:4]) if results else "沒有資料。"
    with open("進出場追蹤.md", "w", encoding="utf-8") as f:
        f.write(f"# 目前波段下跌反彈進出場追蹤器：{title}\n\n漲跌門檻：{threshold():g}%\n\n{body}{note}\n\n達標率＝實際值 ÷ 歷史中位數。\n")


if __name__ == "__main__":
    main()
