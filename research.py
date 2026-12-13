"""Nghiên cứu sâu một ý tưởng app bất kỳ (dùng cho tab "Nghiên cứu" trên dashboard).

Các bước: Claude gợi ý từ khóa -> tìm đối thủ Play + App Store -> đọc review 1–2 sao của đối thủ lớn
-> tìm bài liên quan trên Hacker News / Reddit -> Claude viết báo cáo + chấm điểm -> lưu thành thẻ ý tưởng.
"""
import logging
import time

from pydantic import BaseModel

import config
import db
import ideas
from sources import hn, playreviews, reddit
from sources.common import http_json

log = logging.getLogger("research")


class Plan(BaseModel):
    title: str
    play_keywords: list[str]
    discussion_query: str


class Complaint(BaseModel):
    issue: str
    how_common: str
    example_quote: str


class Report(BaseModel):
    verdict: str                 # "Nên làm" | "Cân nhắc" | "Không nên"
    summary: str
    one_liner: str
    problem: str
    target_user: str
    category: str
    demand_notes: str
    top_complaints: list[Complaint]
    gaps: list[str]
    differentiation: str
    mvp_features: list[str]
    monetization: str
    risks: list[str]
    build_difficulty: int


def _discussions(query):
    out = []
    try:
        res = http_json("https://hn.algolia.com/api/v1/search",
                        {"query": query, "tags": "(story,comment)", "hitsPerPage": 15})
        for h in res.get("hits", []):
            out.append({"source": "hn", "title": h.get("title") or h.get("story_title") or "",
                        "body": hn._text(h.get("story_text") or h.get("comment_text"))[:400],
                        "url": f"https://news.ycombinator.com/item?id={h['objectID']}",
                        "score": h.get("points") or 0})
    except Exception as e:
        log.warning("HN lỗi: %r", e)
    try:
        tok = reddit._token()
        if tok:
            res = http_json("https://oauth.reddit.com/search", {"q": query, "sort": "relevance",
                                                                "t": "year", "limit": 25},
                            headers={"Authorization": f"Bearer {tok}", "User-Agent": reddit._ua()})
            for p in res["data"]["children"]:
                d = p["data"]
                out.append({"source": f"r/{d.get('subreddit')}", "title": d.get("title"),
                            "body": (d.get("selftext") or "")[:400],
                            "url": "https://www.reddit.com" + d.get("permalink", ""),
                            "score": d.get("score") or 0})
    except Exception as e:
        log.warning("Reddit lỗi: %r", e)
    return out


def run(text, progress=lambda msg: None):
    """Nghiên cứu ý tưởng `text`. Trả về id thẻ ý tưởng đã lưu."""
    con = db.connect()
    model = config.RESEARCH_MODEL

    progress("Claude đang hiểu ý tưởng và chọn từ khóa…")
    plan = ideas.ask(model, (
        f"Ý tưởng app cần nghiên cứu: «{text}»\n\n"
        "Đặt tên ngắn cho ý tưởng (title, tiếng Việt), 3 từ khóa tiếng Anh người dùng sẽ gõ trên Google Play "
        "để tìm app loại này (play_keywords), và 1 câu tìm kiếm tiếng Anh ngắn để tìm thảo luận trên "
        "Reddit/Hacker News (discussion_query)."), Plan, max_tokens=2000, effort="low", purpose="nghiên cứu")

    progress(f"Tìm đối thủ cho: {', '.join(plan.play_keywords)}…")
    comps = ideas.all_competitors(con, plan.play_keywords)

    play = [c for c in comps if c.get("store") == "Google Play"][:5]
    reviews_txt, review_rows = [], []
    for i, c in enumerate(play, 1):
        progress(f"Đọc review 1–2 sao của đối thủ {i}/{len(play)}: {c['title']}…")
        items = playreviews.fetch_low_star(c["app_id"], n=60)
        rows = playreviews.to_rows(c["app_id"], c["title"], items)
        review_rows += rows
        reviews_txt += [f"- [{c['title']}] {r['body'][:300]}" for r in rows[:25]]
    db.add_signals(con, review_rows)

    progress("Tìm thảo luận trên Hacker News / Reddit…")
    disc = _discussions(plan.discussion_query)

    comp_txt = "\n".join(
        f"- {c.get('store')}: {c['title']} · {c.get('installs') or c.get('ratings') or '?'} "
        f"{'cài' if c.get('installs') else 'đánh giá'} · điểm {c.get('score') or '?'} · "
        f"1–2★ {format(c['low_share'], '.0%') if c.get('low_share') is not None else '?'} · "
        f"{'QC ' if c.get('ads') else ''}{'IAP' if c.get('iap') else ''} · ra mắt {c.get('released') or '?'}"
        for c in comps)
    disc_txt = "\n".join(f"- ({d['source']}, {d['score']} điểm) {d['title']} — {d['body'][:250]}" for d in disc)

    progress("Claude đang viết báo cáo…")
    t = time.time()
    rep = ideas.ask(model, (
        f"Ý tưởng: «{text}» (tên: {plan.title})\n\n"
        f"<competitors>\n{comp_txt or '(không tìm thấy)'}\n</competitors>\n\n"
        f"<low_star_reviews>\n{chr(10).join(reviews_txt) or '(không có)'}\n</low_star_reviews>\n\n"
        f"<discussions>\n{disc_txt or '(không có)'}\n</discussions>\n\n"
        "Viết báo cáo nghiên cứu cho một indie developer: verdict là một trong 'Nên làm', 'Cân nhắc', "
        "'Không nên'; summary 3–5 câu; demand_notes nói nhu cầu thể hiện qua số liệu trên; top_complaints "
        "là 3–6 vấn đề người dùng chê đối thủ nhiều nhất (how_common: 'rất nhiều'/'nhiều'/'thỉnh thoảng', "
        "example_quote trích nguyên văn ngắn từ review); gaps là khoảng trống thị trường; differentiation "
        "là cách làm khác để thắng; mvp_features 3–6 tính năng; risks 2–4 rủi ro; build_difficulty 1–5. "
        "Chỉ dựa trên dữ liệu được cung cấp, nói rõ khi dữ liệu ít."), Report, effort="medium", purpose="nghiên cứu")
    log.info("Báo cáo xong sau %.0f giây", time.time() - t)

    idea = {"title": plan.title, "one_liner": rep.one_liner, "problem": rep.problem,
            "target_user": rep.target_user, "category": rep.category,
            "search_keywords": plan.play_keywords, "mvp_features": rep.mvp_features,
            "monetization": rep.monetization, "differentiation": rep.differentiation,
            "build_difficulty": rep.build_difficulty, "evidence_ids": [r["id"] for r in review_rows[:30]]}
    scores = ideas.score(comps, review_rows, rep.build_difficulty)
    report = rep.model_dump() | {"query": text, "discussions": disc}
    return ideas.save_idea(con, idea, comps, scores, origin="research", report=report)
