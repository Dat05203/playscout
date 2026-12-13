"""Idea Studio: viết bản brief MVP (không cần Claude) từ số liệu app/ngách + điểm đau,
xuất Markdown và prompt "vibe code" để dán vào Claude Code / Cursor.

Mọi câu trong brief chia 3 loại: QUAN SÁT (số liệu thu được), SUY LUẬN (từ quy tắc), GIẢ THUYẾT (cần kiểm chứng).
"""
import re
from datetime import date

import pandas as pd

import niches

PERSONA = {
    "Personalization": "người thích trang trí điện thoại (hình nền, giao diện, bàn phím, icon)",
    "Tools": "người cần một tiện ích nhanh, nhẹ trên điện thoại",
    "Productivity": "người muốn sắp xếp công việc / thời gian tốt hơn",
    "Lifestyle": "người dùng phổ thông quan tâm thói quen, tín ngưỡng, đời sống hằng ngày",
    "Health & Fitness": "người muốn theo dõi sức khỏe / tập luyện đều đặn",
    "Education": "người học (học sinh, người đi làm học thêm kỹ năng / ngôn ngữ)",
    "Entertainment": "người dùng giải trí, thích nội dung vui / lạ, dễ chia sẻ",
    "Photography": "người chụp và chỉnh ảnh trên điện thoại",
    "Music & Audio": "người nghe nhạc / âm thanh, nhạc chuông, âm thanh thư giãn",
    "Books & Reference": "người tra cứu / đọc tài liệu, hướng dẫn",
    "Finance": "người muốn quản lý tiền cá nhân",
    "Communication": "người cần liên lạc / gọi / nhắn tin",
    "Art & Design": "người thích vẽ, tô màu, thiết kế",
    "Video Players & Editors": "người làm / chỉnh video ngắn trên điện thoại",
}
STACK_BASE = ["Flutter (hoặc React Native + Expo) — 1 code chạy Android, sau này lên iOS",
              "Lưu dữ liệu trên máy: SQLite / Hive / MMKV (chưa cần server)",
              "Firebase Analytics + Crashlytics (đo giữ chân, lỗi)"]
VALIDATION = [
    "Kiểm tra từ khóa: gõ 3–5 từ khóa chính vào ô tìm kiếm Google Play, xem gợi ý và top 10 app (tab Từ khóa của PlayScout).",
    "Đọc 30–50 review 1–3★ của 3 đối thủ lớn nhất, đếm lại điểm đau bằng tay (Review Miner).",
    "Làm 1 trang landing + 3 ảnh chụp màn hình giả, chạy quảng cáo nhỏ ($20–50) hoặc đăng cộng đồng → đo tỷ lệ bấm / để lại email.",
    "Hỏi 5 người đang dùng app đối thủ: họ ghét điều gì nhất, có trả tiền để hết không.",
    "Ra bản thử (closed testing 20 người / 14 ngày theo yêu cầu Google Play), đo giữ chân ngày 1 và ngày 7 trước khi làm thêm tính năng.",
]
UNKNOWNS = ["Giữ chân người dùng (D1/D7) của đối thủ — Google Play không công bố",
            "Doanh thu thật và chi phí mua người dùng (UA) của đối thủ",
            "Lượt cài đến từ tìm kiếm tự nhiên hay từ quảng cáo"]


def _kw_from_title(title, developer="", niche_key=None):
    """Từ khóa từ tên app, bỏ tên thương hiệu (từ nằm trong tên nhà phát triển); ưu tiên từ khóa ngách."""
    dev = re.sub(r"[^a-z0-9]", "", (developer or "").lower())
    words = [w for w in niches._tokens(title) if not (dev and w in dev)]
    main = niche_key.split("|")[-1] if isinstance(niche_key, str) else None
    return list(dict.fromkeys(([main] if main else []) + words))[:4]


def _pains_text(pain_df, n_reviews):
    if pain_df is None or pain_df.empty:
        return [], []
    p = pain_df.head(3)
    obs = [f"{x['share']:.0%} trong {n_reviews} review 1–3★ chê *{x['pain'].lower()}*" for _, x in p.iterrows()]
    fix = [f"{niches.FIX[x['pain']]} (vì {x['share']:.0%} review chê {x['pain'].lower()})" for _, x in p.iterrows()]
    return obs, fix


def build(target, apps, pain_df=None, n_reviews=0, keywords=None):
    """target: dòng app (Series) hoặc dòng ngách (Series có 'niche_key').
    apps: các app đối thủ / trong ngách (DataFrame, đã có cột chỉ số)."""
    is_niche = "niche" in target.index
    genre = target.get("genre") or ""
    typ = target.get("type") or "App"
    kw = keywords or (target["keywords"].split(", ") if is_niche else _kw_from_title(target["title"], target.get("developer"), target.get("niche_key")))
    apps = apps.sort_values("installs", ascending=False)
    leaders = apps.head(3)
    leader_txt = ", ".join(f"{r['title']} ({r['installs']:,.0f} cài, {r['score']:.1f}★)" if pd.notna(r["score"])
                           else f"{r['title']} ({r['installs']:,.0f} cài)" for _, r in leaders.iterrows())
    pains_obs, fixes = _pains_text(pain_df, n_reviews)
    flags = str(target.get("feas_flags") or "")
    heavy = [f[2:] for f in flags.split(", ") if f.startswith("⚠")]
    mon = apps["monetization"].value_counts()
    mon_main = mon.idxmax() if len(mon) else "ads"
    weeks = int(target.get("mvp_weeks") or analyticsweeks(target))
    name = target["niche"] if is_niche else target["title"]

    # Quan sát
    obs = []
    if is_niche:
        obs.append(f"Ngách có {int(target['n_apps'])} app, {int(target['n_growing'])} app ra mắt trong 1 năm đang tăng; "
                   f"nhóm app mới cộng lại ~{target['new_per_day']:,.0f} cài/ngày.")
        obs.append(f"Top 3 chiếm {target['top3_share']:.0%} lượt cài, studio lớn chiếm {target['big_share']:.0%}.")
    else:
        obs.append(f"{target['title']} ({target['developer']}): {target['installs']:,.0f} cài, ~{target['per_day']:,.0f} cài/ngày "
                   f"({target['basis']}), {int(target['age_days']) if pd.notna(target['age_days']) else '?'} ngày tuổi, "
                   f"{target['score']:.2f}★." if pd.notna(target["score"]) else f"{target['title']}: {target['installs']:,.0f} cài.")
        if pd.notna(target.get("comp_n")):
            obs.append(f"Cạnh tranh {target['ocean']}: {int(target['comp_n'])} đối thủ ≥ 10k cài, "
                       f"{int(target['comp_big'])} đối thủ ≥ 1M cài.")
    if leader_txt:
        obs.append(f"Dẫn đầu: {leader_txt}.")
    obs += [f"Review: {t}." for t in pains_obs]
    obs.append(f"Kiếm tiền phổ biến: " + ", ".join(f"{k} ({v})" for k, v in mon.head(3).items()) + ".")

    # MVP
    core = " / ".join(kw[:2]) if kw else genre.lower()
    feats = [f"Tính năng lõi: {core} — làm thật tốt 1 việc, mở app là dùng được ngay (≤ 2 chạm)",
             "Không bắt đăng nhập; lưu dữ liệu trên máy",
             "Onboarding 1 màn, hỏi quyền đúng lúc cần (không xin hết lúc mở app)"]
    if any("paywall" in f.lower() or "quảng cáo" in f.lower() for f in fixes):
        feats.append("Kiếm tiền nhẹ nhàng: dùng thử thật, 1 gói trọn đời + 1 gói tháng rẻ; quảng cáo không chen giữa thao tác")
    else:
        feats.append(f"Kiếm tiền theo kiểu đối thủ đang chạy ({mon_main}), nhưng ít gây khó chịu hơn")
    if "dùng hằng ngày" in flags:
        feats.append("Nhắc nhở / widget màn hình chính để người dùng quay lại mỗi ngày")
    feats.append("Màn cài đặt tối giản + nút góp ý (gửi email) để thu tính năng người dùng muốn")

    non_goals = ["Không làm tài khoản / đồng bộ đám mây ở bản đầu",
                 "Không làm mạng xã hội, chat, bình luận",
                 "Không làm nhiều ngôn ngữ — tiếng Anh trước, thị trường US",
                 "Không làm tính năng thứ 2 trước khi đo giữ chân của tính năng lõi"]
    stack = list(STACK_BASE)
    if mon_main in ("iap", "iap+ads"):
        stack.append("RevenueCat (gói đăng ký / trọn đời)")
    if mon_main in ("ads", "iap+ads"):
        stack.append("AdMob (banner + rewarded, tránh interstitial dày)")
    if any("API AI" in h for h in heavy):
        stack.append("Server trung gian nhỏ (Cloudflare Workers / Firebase Functions) để giấu khóa API AI và giới hạn chi phí")

    risks = []
    if pd.notna(target.get("comp_big")) and target["comp_big"] >= 5:
        risks.append(f"Nhiều đối thủ mạnh ({int(target['comp_big'])} app ≥ 1M cài) — cần điểm khác biệt rõ để không chìm.")
    if is_niche and target.get("top3_share", 0) > 0.8:
        risks.append(f"Top 3 chiếm {target['top3_share']:.0%} — thị trường tập trung.")
    if target.get("warn"):
        risks.append(f"App gốc có cảnh báo ({target['warn']}) — lượt cài có thể không tự nhiên.")
    risks += [f"Nặng: {h}" for h in heavy]
    if genre in ("Finance", "Medical", "Health & Fitness"):
        risks.append("Thể loại có chính sách Google Play chặt (tài chính / sức khỏe) — đọc kỹ chính sách trước khi làm.")
    if not risks:
        risks.append("Chưa thấy rủi ro lớn từ số liệu — vẫn cần kiểm chứng nhu cầu trước khi code.")

    return {
        "title": f"MVP: {core}" if kw else f"MVP cho {name}",
        "source": ("ngách " if is_niche else "app ") + name,
        "type": typ, "genre": genre, "target_market": "US · tiếng Anh",
        "persona": PERSONA.get(genre, f"người đang tìm app về {core}"),
        "problem": (pains_obs[0][0].upper() + pains_obs[0][1:]) if pains_obs
        else f"Người dùng đang cài nhiều app về {core} nhưng chưa có số liệu điểm đau — cần đọc review.",
        "observations": obs,
        "differentiation": fixes or ["Chưa có review — chạy Review Miner để biết nên làm khác ở đâu."],
        "mvp_features": feats,
        "non_goals": non_goals,
        "tech_stack": stack,
        "build_days": f"{max(5, (weeks - 1) * 5)}–{weeks * 7} ngày (1 người, ước tính theo độ khó "
                      f"{float(target.get('difficulty') or 2.5):.1f}/5)",
        "monetization": [f"Đối thủ chủ yếu dùng {mon_main}",
                         "Giả thuyết: người dùng chịu trả 1 lần $3–10 để bỏ quảng cáo / mở khóa đầy đủ"],
        "aso_keywords": list(dict.fromkeys(kw + [w for w in (keywords or [])]))[:10],
        "validation": VALIDATION,
        "risks": risks,
        "unknowns": UNKNOWNS,
        "competitors": leaders[["title", "installs", "score", "url"]].to_dict("records") if len(leaders) else [],
        "score": target.get("opportunity") if not is_niche else target.get("score"),
        "confidence": target.get("confidence"),
        "made": date.today().isoformat(),
    }


def analyticsweeks(target):
    import analytics
    return analytics.mvp(float(target.get("difficulty") or 2.5))[1]


def _list(items):
    return "\n".join(f"- {x}" for x in items)


def to_markdown(b):
    comp = "\n".join(f"- [{c['title']}]({c['url']}) — {c['installs']:,.0f} cài"
                     + (f", {c['score']:.1f}★" if pd.notna(c.get("score")) else "") for c in b["competitors"])
    sc = f"{b['score']:.0f}/100" if b.get("score") is not None and pd.notna(b.get("score")) else "–"
    return f"""# {b['title']}

*Từ {b['source']} · {b['type']} · {b['genre']} · thị trường {b['target_market']} · điểm {sc}
· độ tin cậy {b.get('confidence') or '–'} · tạo {b['made']} bởi PlayScout (viết theo quy tắc, chưa qua AI)*

## Người dùng mục tiêu
{b['persona']}

## Vấn đề
{b['problem']}

## Quan sát (số liệu thu được)
{_list(b['observations'])}

## Làm khác đối thủ thế nào (suy luận)
{_list(b['differentiation'])}

## Tính năng MVP
{_list(b['mvp_features'])}

## Không làm ở bản đầu
{_list(b['non_goals'])}

## Công nghệ đề xuất
{_list(b['tech_stack'])}

**Thời gian làm:** {b['build_days']}

## Kiếm tiền (giả thuyết)
{_list(b['monetization'])}

## Từ khóa ASO
{', '.join(b['aso_keywords'])}

## Kiểm chứng trước khi code
{_list(b['validation'])}

## Rủi ro
{_list(b['risks'])}

## Chưa biết
{_list(b['unknowns'])}

## Đối thủ tham khảo
{comp or '- (chưa có)'}
"""


def to_prompt(b):
    """Prompt tiếng Anh để dán vào Claude Code / Cursor khởi tạo dự án MVP."""
    comp = ", ".join(c["title"] for c in b["competitors"]) or "n/a"
    return f"""You are a senior mobile engineer helping a solo indie developer ship an MVP fast.

## Product
- Working title: {b['title']}
- Category: {b['type']} / {b['genre']} on Google Play, market: US, English
- Target user: {b['persona']}
- Problem (from competitor reviews): {b['problem']}
- Competitors: {comp}

## How we differ (from 1–3★ reviews of competitors)
{_list(b['differentiation'])}

## MVP scope
{_list(b['mvp_features'])}

## Out of scope for v1
{_list(b['non_goals'])}

## Tech
{_list(b['tech_stack'])}

## Monetization hypothesis
{_list(b['monetization'])}

## Instructions
1. Inspect the current folder, then propose the project structure and the screen list (max 5 screens) before writing code.
2. Scaffold the app, implement the core feature first, keep everything offline-first with local storage.
3. Add analytics events for: app_open, core_action_done, paywall_view, purchase, day-1 return.
4. Write a short README with setup/run commands and a manual test checklist.
5. Keep code simple, typed, small commits. Ask me before adding any paid service, backend, or new permission.
6. The Vietnamese text above is the owner's notes; write code identifiers and UI strings in English.
"""
