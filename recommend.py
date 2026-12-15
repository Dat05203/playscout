"""Đề xuất nên làm gì (dev solo / vibe code): chấm từng ngách theo 10 chỉ tiêu, trọng số do người dùng chỉnh.

Mỗi chỉ tiêu là một số 0–1 (càng cao càng tốt cho người làm một mình). Điểm tổng = trung bình có trọng số × 100.
"""
import json
import re

import numpy as np
import pandas as pd

import analytics

# key: (tên hiển thị, giải thích, trọng số mặc định)
CRITERIA = {
    "demand": ("Nhu cầu", "Tổng lượt cài/ngày của các app mới (≤ 1 năm) trong ngách. Cao = người dùng đang tìm.", 15),
    "momentum": ("Đà tăng", "Số app mới đang tăng nhanh. Nhiều app mới lên được = cửa vẫn còn mở cho người mới.", 10),
    "newbie_rev": ("App mới kiếm được", "Doanh thu thô ước tính/tháng của app mới ở mức giữa trong ngách "
                   "(lượt cài × doanh thu/lượt cài theo kiểu kiếm tiền).", 15),
    "arpu": ("Tiền trên mỗi người dùng", "Ngách mà app có IAP/gói thuê bao và thể loại người dùng chịu trả tiền "
             "(ảnh, năng suất, học, sức khỏe…) thì mỗi lượt cài đáng tiền hơn chỉ chạy quảng cáo.", 10),
    "ease": ("Dễ làm một mình", "Độ khó kỹ thuật và thời gian làm MVP cho 1 người vibe code.", 15),
    "indie": ("Dev nhỏ thắng được", "Tỷ lệ lượt cài của app mới thuộc về dev nhỏ (không phải studio lớn).", 10),
    "open": ("Ít bị thống trị", "Top 3 app và studio lớn không chiếm gần hết lượt cài.", 5),
    "gap": ("Khoảng trống chất lượng", "Nhiều review 1–2★ = người dùng chưa hài lòng, làm tốt hơn là có khách.", 5),
    "low_cost": ("Chi phí vận hành thấp", "Không phụ thuộc server, AI hay API trả tiền theo từng lượt dùng "
                 "(chat AI, tạo ảnh/video, dịch, VPN…). Chạy được offline thì lãi gần như trọn.", 10),
    "safe": ("Ít rủi ro chính sách", "Tránh nhóm dễ bị Google Play từ chối/gỡ: y tế, vay tiền, cờ bạc, trẻ em, "
             "VPN, dọn rác/tăng tốc máy, theo dõi điện thoại…", 5),
}
DEFAULT_WEIGHTS = {k: v[2] for k, v in CRITERIA.items()}

PRESETS = {
    "Cân bằng": DEFAULT_WEIGHTS,
    "Tiền là chính": dict(demand=15, momentum=5, newbie_rev=25, arpu=20, ease=10, indie=5, open=5, gap=5,
                          low_cost=10, safe=0),
    "Làm nhanh, ít rủi ro": dict(demand=10, momentum=5, newbie_rev=10, arpu=5, ease=25, indie=10, open=5, gap=5,
                                 low_cost=15, safe=10),
    "Ít cạnh tranh": dict(demand=10, momentum=15, newbie_rev=10, arpu=5, ease=10, indie=20, open=15, gap=10,
                          low_cost=5, safe=0),
}

COST_WORDS = r"\b(ai|gpt|chatgpt|chatbot|chat|video|videos|translate|translator|translation|vpn|proxy|stream|" \
             r"streaming|tv|live|cloud|voice|avatar|headshot|enhance|enhancer|remover|generator|dubbing|" \
             r"face|swap|anime)\b"
RISK_WORDS = r"\b(vpn|proxy|loan|loans|cash|earn|money|bet|betting|casino|slots|crypto|bitcoin|kids|kid|baby|" \
             r"toddler|doctor|blood|pressure|sugar|pregnancy|diabetes|spy|tracker|track|locator|cleaner|booster|" \
             r"battery|recorder|prank|fake|hack|followers|likes)\b"
RISK_GENRES = {"Medical", "Finance", "Dating", "Casino", "Parenting", "Health & Fitness"}


def _flag(titles, pattern):
    return titles.str.lower().str.contains(pattern, regex=True, na=False).astype(float)


def clone_candidates(apps_df):
    """App mẫu nên clone trong một nhóm app: app mới (≤ 1 năm), đang có tiền, dev nhỏ, dễ làm, còn bị chê.

    Trả về bảng đã xếp theo clone_score (0–100) kèm cột clone_why (lý do ngắn).
    """
    a = apps_df[apps_df["new_1y"].fillna(False).astype(bool) & (apps_df["warn"].fillna("") == "")
                & (apps_df["installs"] >= 1000)].copy()
    if a.empty:
        return a
    pct = lambda s: s.rank(pct=True) if len(s) > 1 else s * 0 + 1  # noqa: E731
    rev = pct(np.log1p(a["rev_month"].fillna(0)))
    speed = pct(np.log1p(a["per_day"].fillna(0)))
    indie = a["indie"].fillna(False).astype(float)
    ease = ((5 - a["difficulty"]) / 4).clip(0, 1)
    weak = (((4.7 - a["score"]) / 1.0).clip(0, 1).fillna(0.3) * 0.5
            + (a["low_share"] / 0.4).clip(0, 1).fillna(0.3) * 0.5)
    a["clone_score"] = (100 * (0.35 * rev + 0.20 * speed + 0.15 * indie + 0.15 * ease + 0.15 * weak)).round()
    a["clone_why"] = [_why(r) for r in a.itertuples()]
    return a.sort_values("clone_score", ascending=False)


def _why(r):
    out = []
    months = max(1, round((r.age_days or 0) / 30))
    out.append(f"ra mắt {months} tháng đã kiếm ~${r.rev_month:,.0f}/tháng" if pd.notna(r.rev_month) and r.rev_month
               else f"ra mắt {months} tháng")
    out.append(f"{r.per_day:,.0f} lượt cài/ngày" if pd.notna(r.per_day) else "")
    out.append("dev nhỏ" if r.indie else "studio lớn")
    out.append(f"MVP {r.mvp}")
    if pd.notna(r.score) and (r.score < 4.3 or (pd.notna(r.low_share) and r.low_share >= 0.2)):
        lw = f", {r.low_share:.0%} review 1–2★" if pd.notna(r.low_share) else ""
        out.append(f"{r.score:.1f}★{lw}: còn chỗ làm tốt hơn")
    elif pd.notna(r.score):
        out.append(f"{r.score:.1f}★: app làm tốt, phải khác biệt rõ")
    return " · ".join(x for x in out if x)


def build(apps_df, niche_df):
    """Bảng ngách + điểm thành phần s_<chỉ tiêu> (0–1) và các số liệu giải thích."""
    if niche_df.empty:
        return niche_df
    a = apps_df[apps_df["niche_key"].isin(niche_df["niche_key"])].copy()
    boost = np.where(a["genre"].isin(analytics.REV_BOOST_GENRES) & (a["monetization"] != "ads"), 1.5, 1.0)
    a["rpi"] = a["monetization"].map(analytics.REV_PER_INSTALL).fillna(0) * boost
    a["cost"] = _flag(a["title"], COST_WORDS)
    a["risk"] = np.maximum(_flag(a["title"], RISK_WORDS), a["genre"].isin(RISK_GENRES).astype(float) * 0.6)
    new = a[a["new_1y"].fillna(False).astype(bool) & (a["warn"].fillna("") == "")]

    g = a.groupby("niche_key")
    gn = new.groupby("niche_key")
    rows = pd.DataFrame({
        "rpi": g["rpi"].mean(),
        "iap_share": g["monetization"].apply(lambda s: s.isin(["iap", "iap+ads"]).mean()),
        "cost_share": g["cost"].mean(),
        "risk_share": g["risk"].mean(),
        "n_new": gn.size(),
        "rev_new_med": gn["rev_month"].median(),
        "rev_new_top": gn["rev_month"].max(),
        "indie_inst": gn.apply(lambda x: (x["per_day"] * x["indie"].astype(bool)).sum() / x["per_day"].sum()
                               if x["per_day"].sum() else np.nan, include_groups=False),
    })
    best = {}
    for key, grp in a.groupby("niche_key"):
        c = clone_candidates(grp)
        if len(c):
            best[key] = (c.iloc[0]["title"], c.iloc[0]["app_id"])
    rows["clone_title"] = pd.Series({k: v[0] for k, v in best.items()})
    rows["clone_id"] = pd.Series({k: v[1] for k, v in best.items()})
    n = niche_df.merge(rows, left_on="niche_key", right_index=True, how="left")
    n["n_new"] = n["n_new"].fillna(0).astype(int)
    pct = lambda s: s.rank(pct=True)  # noqa: E731
    n["s_demand"] = n["s_demand"]
    n["s_momentum"] = n["s_momentum"]
    n["s_newbie_rev"] = pct(np.log1p(n["rev_new_med"].fillna(0)))
    n["s_arpu"] = (n["rpi"].fillna(0) / 0.2).clip(0, 1) * 0.7 + n["iap_share"].fillna(0) * 0.3
    n["s_ease"] = n["s_ease"]
    n["s_indie"] = n["indie_inst"].fillna(0.3)
    n["s_open"] = n["s_open"]
    n["s_gap"] = n["s_gap"]
    n["s_low_cost"] = 1 - n["cost_share"].fillna(0)
    n["s_safe"] = 1 - n["risk_share"].fillna(0)
    n["mvp_weeks"] = n["difficulty"].map(lambda d: analytics.mvp(d)[1])
    return n


def score(n, weights):
    """Thêm cột solo (0–100) theo trọng số; trọng số 0 = bỏ qua chỉ tiêu."""
    tot = sum(weights.values()) or 1
    s = sum(n[f"s_{k}"].fillna(0) * w for k, w in weights.items()) / tot
    n = n.copy()
    n["solo"] = (100 * s).round()
    return n.sort_values(["solo", "rev_new_med"], ascending=False).reset_index(drop=True)


def contributions(row, weights):
    """[(tên, điểm thành phần 0–1, trọng số %, điểm đóng góp)] cho một ngách."""
    tot = sum(weights.values()) or 1
    out = []
    for k, (name, _, _) in CRITERIA.items():
        v = float(row.get(f"s_{k}") or 0)
        w = weights.get(k, 0) / tot
        out.append((k, name, v, w, 100 * v * w))
    return out


def reasons(row, weights):
    """(điểm mạnh, cần lưu ý) — câu ngắn tiếng Việt từ số liệu."""
    good, bad = [], []
    rev = row.get("rev_new_med")
    if pd.notna(rev) and rev >= 1000:
        good.append(f"App mới ở mức giữa kiếm khoảng **${rev:,.0f}/tháng** (ước tính thô), app mới tốt nhất "
                    f"khoảng ${row['rev_new_top']:,.0f}/tháng.")
    elif pd.notna(rev):
        bad.append(f"App mới ở mức giữa chỉ kiếm khoảng ${rev:,.0f}/tháng. Phải lọt top mới có tiền.")
    if row["n_growing"] >= 3:
        good.append(f"{int(row['n_growing'])} app mới đang tăng nhanh, nên người đến sau vẫn có chỗ.")
    elif row["n_growing"] == 0:
        bad.append("Chưa thấy app mới nào tăng nhanh. Ngách có thể đã bão hòa.")
    if row["difficulty"] <= 2.2:
        good.append(f"Dễ làm: MVP khoảng {row['mvp']} cho 1 người.")
    elif row["difficulty"] >= 3.3:
        bad.append(f"Khó làm một mình (độ khó {row['difficulty']:.1f}/5, MVP {row['mvp']}).")
    if pd.notna(row.get("indie_inst")) and row["indie_inst"] >= 0.6:
        good.append(f"Dev nhỏ đang chiếm {row['indie_inst']:.0%} lượt cài của app mới.")
    elif pd.notna(row.get("indie_inst")) and row["indie_inst"] < 0.3:
        bad.append(f"App mới chủ yếu của studio lớn (dev nhỏ chỉ {row['indie_inst']:.0%} lượt cài).")
    if row["iap_share"] >= 0.6:
        good.append(f"{row['iap_share']:.0%} app trong ngách bán IAP/gói thuê bao, nên người dùng quen trả tiền.")
    elif row["iap_share"] < 0.25:
        bad.append("Đa số app chỉ sống bằng quảng cáo. Cần lượng cài lớn mới có lãi.")
    if row["cost_share"] >= 0.3:
        bad.append(f"{row['cost_share']:.0%} app cần server/AI/API. Mỗi người dùng tốn tiền, phải thu phí sớm.")
    elif row["cost_share"] == 0:
        good.append("Làm được offline, không tốn tiền server theo người dùng.")
    if row["risk_share"] >= 0.3:
        bad.append("Thuộc nhóm Google Play soi kỹ chính sách. Đọc kỹ policy trước khi làm.")
    if row["low_share"] >= 0.25:
        good.append(f"{row['low_share']:.0%} đánh giá là 1–2★, người dùng đang chê app hiện có.")
    if row["top3_share"] >= 0.8:
        bad.append(f"Top 3 app chiếm {row['top3_share']:.0%} lượt cài.")
    return good, bad


def monetization_tip(row):
    if row["cost_share"] >= 0.3:
        return ("Gói thuê bao tuần/năm với dùng thử 3 ngày, giới hạn số lượt miễn phí mỗi ngày để không lỗ "
                "tiền API. Quảng cáo chỉ là phụ.")
    if row["iap_share"] >= 0.6 or row["genre"] in analytics.REV_BOOST_GENRES:
        return ("Freemium: bản miễn phí đủ dùng, kèm quảng cáo nhẹ. Bán gói Pro (thuê bao năm hoặc mua 1 lần) "
                "để bỏ quảng cáo và mở tính năng nâng cao. Đặt paywall ngay sau lúc người dùng thấy giá trị lần đầu.")
    if row["type"] == "Game":
        return ("Quảng cáo xen kẽ giữa màn và quảng cáo có thưởng (hồi mạng, x2 thưởng). Thêm IAP bỏ quảng cáo "
                "và gói vật phẩm nhỏ.")
    return ("Quảng cáo banner và xen kẽ, cộng IAP bỏ quảng cáo. Ngách này người dùng ít trả tiền nên cần "
            "nhiều lượt cài: đầu tư ASO.")


def load_weights(con):
    r = con.execute("SELECT value FROM settings WHERE key='solo_weights'").fetchone()
    w = {**DEFAULT_WEIGHTS, **(json.loads(r[0]) if r else {})}
    return {k: int(w[k]) for k in CRITERIA}


def save_weights(con, w):
    con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('solo_weights', ?)", (json.dumps(w),))
    con.commit()
