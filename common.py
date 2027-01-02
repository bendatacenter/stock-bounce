"""共用：選標的、抓股價、切波段。"""
import io, os, time
import pandas as pd
import requests
from wave_stats import find_points, load_data

INDEX = {"加權指數": ("^TWII", "加權指數", "^TWII"), "櫃買指數": ("^TWOII", "櫃買指數", "^TWOII")}


def listing():
    """證交所代號表：上市(.TW)、上櫃(.TWO)。回傳 {代號: (名稱, 產業別, 尾碼)}"""
    out = {}
    for mode, suffix in ((2, ".TW"), (4, ".TWO")):
        r = requests.get(f"https://isin.twse.com.tw/isin/C_public.jsp?strMode={mode}", timeout=60)
        r.encoding = "cp950"
        t = pd.read_html(io.StringIO(r.text))[0]
        t.columns = t.iloc[0]
        for _, x in t.iloc[1:].iterrows():
            parts = str(x["有價證券代號及名稱"]).split()
            if len(parts) >= 2:
                out[parts[0]] = (parts[1], str(x["產業別"]).strip(), suffix)
    return out


def targets():
    """依輸入回傳 (標題, [(代號, 名稱, Yahoo代號或None)])"""
    scope = os.getenv("SCOPE") or "加權指數"
    if scope in INDEX:
        return scope, [INDEX[scope]]
    try:
        info = listing()
    except Exception as e:
        print("代號表抓取失敗：", e)
        info = {}

    def item(code, name=""):
        if code in info:
            return code, info[code][0], code + info[code][2]
        return code, name or code, None  # 查不到就兩種尾碼都試

    if scope == "單一股票":
        code = os.getenv("CODE", "").strip().upper()
        if not code:
            raise SystemExit("選「單一股票」時請填代號")
        one = item(code)
        return f"{code} {one[1]}", [one]
    if scope == "自選清單":
        g = os.getenv("GROUP") or "全部"
        w = pd.read_csv("watchlist.csv", dtype=str, encoding="utf-8-sig")
        if g != "全部":
            w = w[w["group"] == g]
        return f"自選清單：{g}", [item(c, n) for c, n in zip(w["code"], w["name"])]
    ind = os.getenv("INDUSTRY", "")
    codes = [c for c, v in info.items() if v[1] == ind and len(c) == 4]
    if not codes:
        raise SystemExit(f"找不到產業類股：{ind}（或代號表抓取失敗）")
    return f"產業類股：{ind}", [item(c) for c in codes]


def threshold():
    """漲跌門檻 %，空白為 10"""
    t = float(os.getenv("THRESHOLD", "").strip().rstrip("%") or 10)
    if not 1 <= t <= 50:
        raise SystemExit("漲跌門檻請填 1～50")
    return t


def build_segments(pts, df):
    """U 高點超過前一個 U（每段第一個 U 和 Top 比）就開新的 Top，波號重編。"""
    rows, seg, n, top, prev_high, prev_drop = [], 0, 0, None, None, None
    for a, b in zip(pts, pts[1:]):
        note, rec = "", None
        if a[0] == "high":
            if top is None:
                seg, top, prev_high = 1, a, a[2]
            n += 1
            wave, prev_drop = f"D{n}", a[2] - b[2]
        else:
            if top is None:
                continue
            wave, rec = f"U{n}", round((b[2] - a[2]) / prev_drop * 100, 1)
        turn = a[0] == "low" and b[3] and b[2] > prev_high
        rows.append({
            "段": seg, "Top日": df.index[top[1]], "Top價": float(top[2]), "wave": wave,
            "起點日": df.index[a[1]], "起點價": float(a[2]),
            "終點日": df.index[b[1]], "終點價": float(b[2]),
            "漲跌幅%": round(float(b[2] / a[2] - 1) * 100, 1), "天數": int(b[1] - a[1]),
            "recovery%": rec, "狀態": "確認" if b[3] else "暫定", "轉Top": bool(turn),
        })
        if turn:
            seg, n, top, prev_high = seg + 1, 0, b, b[2]
        elif a[0] == "low":
            prev_high = b[2]
    return pd.DataFrame(rows)


def letters(k):
    out = ""
    while k:
        k, r = divmod(k - 1, 26)
        out = chr(97 + r) + out
    return out


def labels(w):
    """區段內最高的 Top 叫 Top，之後 Top1、2…，之前 Top-a、-b…；Btm 同號。回傳 {段: 後綴}"""
    tops = w.groupby("段")["Top價"].first()
    order = list(tops.index)
    m = order.index(tops.idxmax())
    return {s: "" if i == m else str(i - m) if i > m else "-" + letters(m - i) for i, s in enumerate(order)}


def analyze(code, yahoo):
    """回傳 (股價, 波段表, 市場別) 或 (None, 原因)。第一個代碼失敗就改試另一個。"""
    if yahoo and yahoo.startswith("^"):
        syms = [yahoo]
    else:
        syms = [code + ".TW", code + ".TWO"]
        if yahoo in syms:
            syms.sort(key=lambda x: x != yahoo)
    reason = "無資料"
    for sym in syms:
        try:
            df = load_data(sym)
            if len(df) < 30:
                reason = f"資料只有 {len(df)} 天"
                continue
            w = build_segments(find_points(df, threshold() / 100), df)
            if len(w):
                market = "指數" if sym.startswith("^") else "上櫃" if sym.endswith(".TWO") else "上市"
                return (df, w, market), ""
            reason = f"沒有超過 {threshold():g}% 的波段"
        except Exception as e:
            reason = f"{type(e).__name__}: {str(e)[:60]}"
    return None, reason


def run_all():
    title, items = targets()
    results, failed = [], []
    for code, name, yahoo in items:
        a, why = analyze(code, yahoo)
        if a:
            results.append((code, name, *a))
        else:
            failed.append(f"{code}（{why}）")
        if len(items) > 1:
            time.sleep(0.3)
    note = f"\n\n抓不到或資料不足：{'、'.join(failed)}" if failed else ""
    return title, len(items) > 1, results, note


def group(wave):
    n = int(wave[1:])
    return f"U{n}" if n <= 4 else "U5以上"


def medians(w, tentative=False):
    u = w[w["wave"].str.startswith("U")]
    if not tentative:
        u = u[u["狀態"] == "確認"]
    out = {}
    for name in ["U1", "U2", "U3", "U4", "U5以上"]:
        x = u[u["wave"].map(group) == name]
        if len(x):
            out[name] = (len(x), x["漲跌幅%"].median(), x["recovery%"].median())
    if len(u):
        out["全部U"] = (len(u), u["漲跌幅%"].median(), u["recovery%"].median())
    return out


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def span(period, start, end, first, last):
    """期間文字，附起訖日期"""
    years = {"近10年": 10, "近5年": 5, "近3年": 3, "近2年": 2, "近1年": 1}
    if start or end:
        name, a, b = "自訂", pd.to_datetime(start) if start else first, pd.to_datetime(end) if end else last
    else:
        name, b = period, last
        a = last - pd.DateOffset(years=years[period]) if period in years else first
    return f"{name}（{a:%Y/%m/%d}～{b:%Y/%m/%d}）"


def big_waves(w):
    """每段一筆大波段：Top→Btm 下跌；若已轉出下一個 Top，含 Btm→Top 反彈"""
    out = []
    for s, x in w.groupby("段"):
        x = x.reset_index(drop=True)
        i = x.loc[x["wave"].str.startswith("D"), "終點價"].idxmin()
        top, low = x.loc[0, "Top價"], x.loc[i, "終點價"]
        d = {"段": s, "top": top, "top日": x.loc[0, "Top日"], "low": low, "low日": x.loc[i, "終點日"],
             "跌": (low / top - 1) * 100, "跌天": int(x.loc[:i, "天數"].sum()), "up": None}
        t = x[x["轉Top"]]
        if len(t):
            hi = t.iloc[-1]["終點價"]
            d.update(up=hi, up日=t.iloc[-1]["終點日"], B=(hi / low - 1) * 100,
                     R=(hi - low) / (top - low) * 100, 漲天=int(x.loc[i + 1:, "天數"].sum()))
        out.append(d)
    return out
