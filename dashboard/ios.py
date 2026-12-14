"""Tra cứu app App Store (iOS) trên trang Tra cứu: bảng kết quả + khung phân tích bên phải."""
import json
import re
from datetime import date

import pandas as pd
import streamlit as st

import data
import v3


@st.cache_data(ttl=3600, show_spinner=False)
def search(term):
    from sources import appstore
    return appstore.search_full(term, limit=50)


@st.cache_data(ttl=3600, show_spinner=False)
def lookup(ios_id):
    from sources import appstore
    return appstore.lookup(ios_id)


@st.cache_data(ttl=3600, show_spinner=False)
def reviews(ios_id):
    from sources import appstore
    return appstore.reviews(ios_id, pages=6)


def parse_id(text):
    """id từ link apps.apple.com/…/id123 hoặc số id."""
    m = re.search(r"apps\.apple\.com/.*?id(\d+)", text or "") or re.fullmatch(r"\s*(?:id)?(\d{6,})\s*", text or "")
    return m.group(1) if m else None


def _age(released):
    try:
        return (date.today() - date.fromisoformat(released)).days
    except (TypeError, ValueError):
        return None


COLS = {
    "icon": st.column_config.ImageColumn("", width="small"),
    "title": st.column_config.TextColumn("App", width="medium"),
    "developer": "Nhà phát triển", "kind": "Loại", "genre": "Thể loại",
    "score": st.column_config.NumberColumn("★", format="%.2f"),
    "ratings": st.column_config.NumberColumn("Đánh giá", format="compact"),
    "price_text": "Giá",
    "age_days": st.column_config.NumberColumn("Tuổi (ngày)", format="%d"),
    "updated": "Cập nhật",
}


def page(text):
    iid = parse_id(text)
    with st.spinner("Đang tìm trên App Store…"):
        try:
            res = [lookup(iid)] if iid else search(text.strip())
        except Exception as e:
            st.error(f"Không tìm được trên App Store: {e}")
            return
    res = [r for r in res if r]
    st.caption(f"{len(res)} app trên App Store (Mỹ) · bấm vào tên app để xem phân tích bên phải · "
               "Apple không công bố lượt tải, nên dùng số đánh giá để đoán độ phổ biến")
    if not res:
        return
    df = pd.DataFrame(res)
    df["age_days"] = df["released"].map(_age)
    df["kind"] = df["is_game"].map({True: "Game", False: "App"})
    df["genre"] = [next((g for g in gs if g != "Games"), g0) if ig else g0
                   for gs, g0, ig in zip(df["genres"], df["genre"], df["is_game"])]
    key = "ios_tbl"
    left, right = st.columns([3, 2], gap="medium")
    show = df[list(COLS) + ["ios_id"]]
    with left:
        ev = st.dataframe(show, key=key, hide_index=True, width="stretch", height=560,
                          column_config={**COLS, "ios_id": None}, on_select="rerun", selection_mode="single-cell")
    r = v3.picked_row(ev)
    sel = show.loc[r, "ios_id"] if r is not None and r < len(show) else st.session_state.get(f"{key}_last")
    if sel is None or not (df["ios_id"] == sel).any():
        sel = df["ios_id"].iloc[0]
    st.session_state[f"{key}_last"] = sel
    with right:
        with st.container(border=True, height=720):
            panel(df[df["ios_id"] == sel].iloc[0].to_dict(), key)


def _android(a):
    """(android_id, cách tìm) — nhớ trong phiên để không tìm lại mỗi lần bấm."""
    memo = st.session_state.setdefault("_ios_android", {})
    if a["ios_id"] not in memo:
        from sources import appstore
        con = data.write_con()
        try:
            memo[a["ios_id"]] = appstore.find_android(con, a["ios_id"], a["title"], a["developer"])
        except Exception as e:
            memo[a["ios_id"]] = (None, f"lỗi: {e}")
        finally:
            con.close()
    return memo[a["ios_id"]]


def _snapshots(a):
    from sources import appstore
    con = data.write_con()
    try:
        return appstore.snapshot(con, a)
    finally:
        con.close()


def panel(a, key):
    h = st.columns([1, 4], vertical_alignment="center")
    if a.get("icon"):
        h[0].image(a["icon"], width=64)
    kind = "Game" if a["is_game"] else "App"
    h[1].markdown(f"**{a['title']}**  \n{a['developer']}  \n"
                  f":gray-badge[:material/phone_iphone: iOS] {kind} · {', '.join(a['genres'][:3]) or a['genre']}")
    if st.button("Thêm vào thẻ ý tưởng", key=f"{key}_addidea_{a['ios_id']}", type="primary", width="stretch",
                 icon=":material/lightbulb:"):
        save_idea(a)
    android_id, method = _android(a)
    b = st.columns(2)
    b[0].link_button("App Store", a["url"], width="stretch", icon=":material/open_in_new:")
    if android_id:
        b[1].link_button("Bản Android", f"https://play.google.com/store/apps/details?id={android_id}",
                         width="stretch", icon=":material/android:")

    snaps = _snapshots(a)
    delta = None
    if len(snaps) >= 2 and snaps[0][1] is not None and a.get("ratings") is not None:
        days = max((date.fromisoformat(snaps[-1][0]) - date.fromisoformat(snaps[0][0])).days, 1)
        delta = f"+{(a['ratings'] - snaps[0][1]) / days:,.0f}/ngày"
    m = st.columns(2)
    m[0].metric("Điểm sao", f"{a['score']:.2f}★" if a.get("score") else "–",
                f"bản hiện tại {a['score_cur']:.2f}★" if a.get("score_cur") else None, delta_color="off")
    m[1].metric("Lượt đánh giá", data.fmt(a.get("ratings")), delta,
                help="Apple không công bố lượt tải. Số đánh giá tăng nhanh = app đang được tải nhiều. "
                     "Tốc độ tăng có khi bạn tra lại app này vào các ngày sau.")
    m = st.columns(2)
    m[0].metric("Giá", a.get("price_text") or "–")
    m[1].metric("Tuổi app", f"{_age(a['released'])} ngày" if _age(a["released"]) is not None else "–")

    chart = data.q("""SELECT chart, category, rank FROM charts WHERE store = 'ios' AND app_id = ?
                      AND day = (SELECT MAX(day) FROM charts WHERE store = 'ios') ORDER BY rank LIMIT 3""",
                   (a["ios_id"],))
    rows = [("Ra mắt", a.get("released") or "–"), ("Cập nhật", a.get("updated") or "–"),
            ("Phiên bản", a.get("version") or "–"), ("Độ tuổi", a.get("age_rating") or "–"),
            ("Dung lượng", f"{a['size_mb']} MB" if a.get("size_mb") else "–"),
            ("Ngôn ngữ", f"{len(a.get('languages') or [])} ngôn ngữ"), ("iOS tối thiểu", a.get("min_os") or "–"),
            ("Top chart", " · ".join(f"#{r.rank} {r.chart} {r.category}" for r in chart.itertuples())
             if len(chart) else "không nằm trong top chart Mỹ"),
            ("Bản Android", f"có ({android_id})" if android_id else f"chưa có — {method}")]
    st.html("<table style='width:100%;font-size:.86rem;border-collapse:collapse'>" + "".join(
        f"<tr><td style='opacity:.65;padding:3px 8px 3px 0;white-space:nowrap;vertical-align:top'>{k}</td>"
        f"<td style='padding:3px 0'>{v}</td></tr>" for k, v in rows) + "</table>")
    if not android_id and "lỗi" not in method:
        st.success("Chưa thấy bản Android: có thể là cơ hội làm bản Android cho nhu cầu này.",
                   icon=":material/lightbulb:")

    t = st.tabs(["Ảnh màn hình", "Review", "Có gì mới", "Mô tả"])
    with t[0]:
        if a.get("screenshots"):
            st.image(a["screenshots"][:8], width=120)
        else:
            st.caption("App không có ảnh màn hình iPhone.")
    with t[1]:
        try:
            rv = pd.DataFrame(reviews(a["ios_id"]))
        except Exception as e:
            st.caption(f"Không đọc được review: {e}")
            rv = pd.DataFrame()
        if rv.empty:
            st.caption("Chưa có review nào.")
        else:
            dist = rv["stars"].value_counts().reindex([5, 4, 3, 2, 1], fill_value=0)
            st.caption(f"{len(rv)} review mới nhất · " + " · ".join(f"{s}★ {n}" for s, n in dist.items()))
            only_bad = st.toggle("Chỉ review chê (1–3★)", value=True, key=f"{key}_bad_{a['ios_id']}")
            show = rv[rv["stars"] <= 3] if only_bad else rv
            st.dataframe(show[["stars", "title", "text", "version", "date"]], hide_index=True, width="stretch",
                         height=300, column_config={"stars": "★", "title": "Tiêu đề", "text": "Nội dung",
                                                    "version": "Bản", "date": "Ngày"})
    with t[2]:
        st.markdown(a.get("release_notes") or "_Không có ghi chú._")
    with t[3]:
        st.markdown((a.get("description") or "").replace("\n", "  \n"))


def save_idea(a):
    import db
    genre = next((g for g in a.get("genres") or [] if g != "Games"), a.get("genre")) if a["is_game"] else a["genre"]
    data.add_idea({
        "day": db.today(), "origin": "brief", "title": f"MVP: {a['title']}",
        "one_liner": f"Từ app iOS {a['title']} ({a['developer']})", "problem": "", "target_user": "",
        "category": genre, "keywords": "[]", "mvp": "[]", "monetization": a.get("price_text") or "",
        "differentiation": "", "build_difficulty": 3, "competitors": "[]", "score": None,
        "report": json.dumps({"app_id": f"ios:{a['ios_id']}", "store": "ios", "icon": a.get("icon"),
                              "is_game": bool(a["is_game"]), "summary": (a.get("description") or "")[:400]},
                             ensure_ascii=False),
        "status": "lưu",
    })
    st.toast("Đã thêm vào Thẻ ý tưởng. Vào trang Thẻ ý tưởng để phân tích AI hoặc làm mockup.")
