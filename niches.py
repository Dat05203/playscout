"""Gom app thành ngách (thể loại + từ khóa đặc trưng trong tên app), chấm điểm ngách,
phân loại điểm đau từ review 1–2★ và viết đề xuất ý tưởng (theo luật, không cần Claude)."""
import re
from collections import Counter

import numpy as np
import pandas as pd

import analytics

STOP = set("""a an and the for of to in on with by your my you me our app apps free pro plus lite best new
top simple easy fast smart all one go hd 2024 2025 2026 3d ai & - – — : | x it is be no from at as or
mobile android phone game games maker tool tools premium daily ultimate real offline online super""".split())
MIN_APPS_PER_TOKEN = 4
GROW_MIN_PER_DAY = 1000  # app mới "đang tăng" nếu ≥ 1.000 cài/ngày

# ---------------------------------------------------------------- phân loại điểm đau

PAIN = [
    ("Quá nhiều quảng cáo", r"\b(ads?|advert\w*|commercials?|pop.?ups?)\b"),
    ("Bắt trả phí / paywall", r"\b(pay\w*|paywall|subscri\w*|premium|money|charg\w*|trial|refund|scam|expensive|price)\b"),
    ("Lỗi / treo / crash", r"\b(crash\w*|bugs?|bugg\w*|freez\w*|glitch\w*|not working|doesn'?t work|stuck|error|broken)\b"),
    ("Kết quả sai / chất lượng kém", r"\b(wrong|inaccurate|fake|bad quality|blurr?y|ugly|terrible|useless|not accurate|poor)\b"),
    ("Chậm / tốn pin", r"\b(slow|lag\w*|loading|battery|heavy)\b"),
    ("Đăng nhập / tài khoản", r"\b(login|log in|sign in|account|password|verification)\b"),
    ("Quyền riêng tư / quyền truy cập", r"\b(privacy|permission\w*|data|spy|track\w*)\b"),
    ("Thiếu tính năng", r"\b(missing|wish|please add|should add|no option|can'?t find|need\w* (a|an|to))\b"),
]
PAIN_RE = [(name, re.compile(p, re.I)) for name, p in PAIN]

FIX = {
    "Quá nhiều quảng cáo": "ít quảng cáo hoặc không quảng cáo, kiếm tiền bằng gói trả một lần / subscription rẻ",
    "Bắt trả phí / paywall": "cho dùng thử thật sự (không khóa ngay màn đầu), giá minh bạch, có gói trọn đời",
    "Lỗi / treo / crash": "làm ổn định, nhẹ, ít tính năng nhưng chạy chắc",
    "Kết quả sai / chất lượng kém": "tập trung chất lượng kết quả ở 1–2 tính năng lõi thay vì nhiều tính năng nửa vời",
    "Chậm / tốn pin": "nhẹ, nhanh, chạy offline được",
    "Đăng nhập / tài khoản": "dùng ngay không cần đăng nhập",
    "Quyền riêng tư / quyền truy cập": "xin ít quyền, xử lý trên máy, nói rõ không thu dữ liệu",
    "Thiếu tính năng": "bổ sung đúng các tính năng người dùng đang xin trong review",
}


def classify(text):
    return [name for name, rx in PAIN_RE if rx.search(text or "")]


def _tokens(title):
    words = re.findall(r"[a-z][a-z0-9']+", (title or "").lower())
    return [w for w in dict.fromkeys(words) if w not in STOP and len(w) > 2]


def assign(df):
    """Gán mỗi app vào một ngách: (Loại, thể loại, từ khóa chính)."""
    df = df.copy()
    df["tokens"] = df["title"].map(_tokens)
    df["gkey"] = df["type"] + "|" + df["genre"].fillna("?")
    keys = []
    for g, part in df.groupby("gkey"):
        genre_words = set(re.findall(r"[a-z]+", g.lower()))
        cnt = Counter(t for ts in part["tokens"] for t in ts if t not in genre_words and t.rstrip("s") not in genre_words)
        for idx, ts in part["tokens"].items():
            good = [t for t in ts if cnt[t] >= MIN_APPS_PER_TOKEN]
            keys.append((idx, f"{g}|{max(good, key=lambda t: cnt[t])}" if good else None))
    k = dict(keys)
    df["niche_key"] = df.index.map(k)
    return df


def build(apps_df, reviews_df=None):
    """Trả về (bảng ngách, bảng app đã gán ngách)."""
    df = assign(apps_df[apps_df["installs"] >= 1000])
    df = df[df["niche_key"].notna()]
    rows = []
    for key, g in df.groupby("niche_key"):
        if len(g) < MIN_APPS_PER_TOKEN:
            continue
        typ, genre, main = key.split("|")
        cnt = Counter(t for ts in g["tokens"] for t in ts if t != main)
        extra = [t for t, c in cnt.most_common(2) if c >= 2]
        name = f"[{typ}] {genre} · " + " · ".join([main] + extra)
        new = g[g["new_1y"] & (g["warn"] == "")]
        growing = new[new["per_day"] >= GROW_MIN_PER_DAY]
        inst = g["installs"].sort_values(ascending=False)
        top3 = inst.head(3).sum() / inst.sum() if inst.sum() else np.nan
        big = (g["big_studio"] * g["installs"]).sum() / inst.sum() if inst.sum() else 0
        diff = float(np.average(g["difficulty"], weights=np.log1p(g["installs"])))
        rows.append(dict(
            niche_key=key, niche=name, type=typ, genre=genre, keywords=", ".join([main] + extra),
            n_apps=len(g), n_growing=len(growing), new_per_day=new["per_day"].sum(),
            all_per_day=g["per_day"].sum(), rev_month=new["rev_month"].sum(),
            top3_share=top3, big_share=big, difficulty=diff, mvp=analytics.mvp(diff)[0],
            avg_score=g["score"].mean(), low_share=g["low_share"].mean(),
            money=g["monetization"].map(analytics.MONEY_FACTOR).mean(),
            app_ids=list(g["app_id"]),
        ))
    n = pd.DataFrame(rows)
    if n.empty:
        return n, df
    pct = lambda s: s.rank(pct=True)  # noqa: E731
    demand = pct(np.log1p(n["new_per_day"]))
    momentum = (n["n_growing"] / 5).clip(0, 1)
    ease = (5 - n["difficulty"]) / 4
    open_ = (1 - n["top3_share"].fillna(1)) * 0.5 + (1 - n["big_share"]) * 0.5
    gap = (n["low_share"].fillna(0.15) / 0.35).clip(0, 1)
    n["s_demand"], n["s_momentum"], n["s_ease"], n["s_open"], n["s_gap"], n["s_money"] = (
        demand, momentum, ease, open_, gap, n["money"])
    n["score"] = (100 * (0.30 * demand + 0.20 * momentum + 0.15 * ease + 0.10 * open_
                         + 0.15 * gap + 0.10 * n["money"])).round()
    for col in ("new_per_day", "all_per_day", "rev_month"):
        n[col] = n[col].round()
    n["has_idea"] = (n["n_growing"] >= 1) & (n["difficulty"] <= 3.3)
    return n.sort_values("score", ascending=False).reset_index(drop=True), df


def pains(reviews_df):
    """reviews_df: cột text. Trả về bảng (điểm đau, số review, %, ví dụ)."""
    if reviews_df is None or reviews_df.empty:
        return pd.DataFrame(columns=["pain", "count", "share", "examples"])
    tags = reviews_df["text"].map(classify)
    total = len(reviews_df)
    out = []
    for name, _ in PAIN:
        mask = tags.map(lambda t: name in t)
        if mask.sum():
            ex = reviews_df.loc[mask, "text"].str.slice(0, 220).head(4).tolist()
            out.append(dict(pain=name, count=int(mask.sum()), share=mask.sum() / total, examples=ex))
    return pd.DataFrame(out).sort_values("count", ascending=False).reset_index(drop=True)


def suggest(niche_row, pain_df, top_apps):
    """Đề xuất ý tưởng dạng markdown, viết theo luật từ số liệu ngách + điểm đau."""
    kw = niche_row["keywords"].split(", ")
    leaders = ", ".join(top_apps["title"].head(3).tolist())
    lines = [f"**Hướng làm:** một app {niche_row['genre'].lower()} về *{' / '.join(kw)}*, "
             f"nhắm vào người dùng đang dùng {leaders}."]
    lines.append(f"\n**Vì sao bây giờ:** {int(niche_row['n_growing'])} app ra mắt trong 1 năm đang tăng "
                 f"≥ {GROW_MIN_PER_DAY:,} cài/ngày; nhóm app mới cộng lại ~{niche_row['new_per_day']:,.0f} cài/ngày.")
    if pain_df is not None and not pain_df.empty:
        diffs = [f"- {FIX[p]} (vì {s:.0%} review 1–2★ chê *{p.lower()}*)"
                 for p, s in zip(pain_df["pain"].head(3), pain_df["share"].head(3))]
        lines.append("\n**Làm khác thế nào:**\n" + "\n".join(diffs))
    else:
        lines.append("\n**Làm khác thế nào:** chưa có review 1–2★ của ngách này — chạy thu review để biết người dùng chê gì.")
    mon = top_apps["monetization"].value_counts().idxmax() if len(top_apps) else "ads"
    lines.append(f"\n**Kiếm tiền:** các app dẫn đầu chủ yếu dùng *{mon}*. "
                 f"**MVP:** khoảng {niche_row['mvp']} cho 1 người (độ khó {niche_row['difficulty']:.1f}/5).")
    risk = []
    if niche_row["top3_share"] > 0.8:
        risk.append(f"top 3 chiếm {niche_row['top3_share']:.0%} lượt cài — khó chen nếu không có điểm khác biệt rõ")
    if niche_row["big_share"] > 0.3:
        risk.append(f"studio lớn chiếm {niche_row['big_share']:.0%}")
    if risk:
        lines.append("\n**Rủi ro:** " + "; ".join(risk) + ".")
    return "\n".join(lines)


# ---------------------------------------------------------------- đối thủ & đại dương xanh/đỏ

COMP_MIN_INSTALLS = 10_000      # chỉ tính đối thủ có ≥ 10k cài
COMP_BIG_INSTALLS = 1_000_000   # đối thủ mạnh
OCEANS = ["🟢 Xanh", "🟡 Vừa", "🔴 Đỏ", "⚪ Chưa rõ"]
MIN_KNOWN_SIMILAR = 3  # < 3 đối thủ đã biết mà còn ≥ 3 app tương tự chưa lấy -> "Chưa rõ"


def ocean(n, big):
    if n >= 20 or big >= 5:
        return OCEANS[2]
    if n <= 6 and big <= 1:
        return OCEANS[0]
    return OCEANS[1]


def competition(apps_df, related_df):
    """Đối thủ của mỗi app = app cùng ngách + app Google Play gợi ý là tương tự (2 chiều),
    bỏ app cùng nhà phát triển, chỉ tính app ≥ 10k cài."""
    df = assign(apps_df)
    inst = df.set_index("app_id")["installs"]
    dev = df.set_index("app_id")["developer"]
    title = df.set_index("app_id")["title"]
    peers = {}
    for _, g in df[df["niche_key"].notna()].groupby("niche_key"):
        ids = set(g["app_id"])
        for a in ids:
            peers[a] = ids - {a}
    rel = related_df[related_df["kind"] == "related"]
    unknown = rel[~rel["related_id"].isin(inst.index)].groupby("app_id").size()
    for a, b in zip(rel["app_id"], rel["related_id"]):
        peers.setdefault(a, set()).add(b)
        peers.setdefault(b, set()).add(a)
    rows = []
    for a in df["app_id"]:
        cs = [c for c in peers.get(a, ()) if c in inst.index and inst[c] >= COMP_MIN_INSTALLS
              and dev.get(c) != dev.get(a)]
        big = [c for c in cs if inst[c] >= COMP_BIG_INSTALLS]
        lead = max(cs, key=lambda c: inst[c]) if cs else None
        miss = int(unknown.get(a, 0))
        unsure = len(cs) < MIN_KNOWN_SIMILAR and miss >= MIN_KNOWN_SIMILAR
        rows.append((a, len(cs), len(big), OCEANS[3] if unsure else ocean(len(cs), len(big)),
                     f"{title[lead]} ({inst[lead]:,.0f})" if lead else "", miss))
    out = pd.DataFrame(rows, columns=["app_id", "comp_n", "comp_big", "ocean", "comp_leader", "comp_missing"])
    return apps_df.merge(out, on="app_id", how="left").assign(niche_key=df["niche_key"].values)
