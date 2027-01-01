"""共用：選標的、抓股價、切波段。"""
import io, os, time
import pandas as pd
import requests
from wave_stats import MIN_SWING, build_waves, find_points, load_data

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


def analyze(code, yahoo):
    """回傳 (股價, 波段表)；抓不到回傳 None"""
    for sym in [yahoo] if yahoo else [code + ".TW", code + ".TWO"]:
        try:
            df = load_data(sym)
            if len(df) < 30:
                continue
            w = build_waves(find_points(df, MIN_SWING), df)
            if len(w):
                for c in ("起點日", "終點日"):
                    w[c] = pd.to_datetime(w[c])
                return df, w
        except Exception as e:
            print(sym, "失敗：", e)
    return None


def run_all():
    title, items = targets()
    results, failed = [], []
    for code, name, yahoo in items:
        a = analyze(code, yahoo)
        if a:
            results.append((code, name, *a))
        else:
            failed.append(code)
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
