"""Phần giao diện bản v3: lọc nhanh, bảng chi tiết bên phải, theo dõi, Review Miner, Idea Studio (brief + prompt)."""
import json
import re

import numpy as np

import pandas as pd
import plotly.express as px
import streamlit as st

import data
import ui

# ---------------------------------------------------------------- lọc nhanh

CHIPS = {
    "gold": (":material/star: Cơ hội vàng", "App ≤ 6 tháng, dưới 3,8★, ≥ 500 cài/ngày, không cảnh báo: nhu cầu có thật nhưng app hiện tại làm kém"),
    "hot": (":material/local_fire_department: Tăng nóng", "Điểm mới nổi ≥ 70"),
    "blue": (":material/water: Đại dương xanh", "≤ 6 đối thủ và ≤ 1 đối thủ mạnh"),
    "mvp": (":material/construction: Vừa sức MVP", "MVP ≤ 6 tuần và không có cờ 'nặng' (server, API AI, dữ liệu tài chính/y tế…)"),
    "soft": (":material/rocket_launch: Soft launch", "Chưa phát hành ở Mỹ, đang thử ở vài nước"),
    "now": (":material/target: Nghiên cứu ngay", "Điểm Cơ hội ≥ 80 và đủ dữ liệu"),
    "chart": (":material/trending_up: Lên hạng chart", "Đang trong top chart Google Play và tăng ≥ 10 bậc hoặc mới vào chart so với lần thu trước"),
}


def chip_pick(key):
    """Hàng nút lọc nhanh (chọn 1 hoặc bỏ chọn)."""
    return st.pills("Lọc nhanh", list(CHIPS), key=key, format_func=lambda k: CHIPS[k][0],
                    help="\n\n".join(f"**{v[0].split(': ', 1)[-1]}**: {v[1]}" for v in CHIPS.values()))


def apply_chip(f, pick):
    if not pick:
        return f
    if pick == "gold":
        f = f[(f["age_days"] <= 180) & (f["score"] < 3.8) & (f["per_day"] >= 500) & (f["warn"] == "")]
    elif pick == "hot":
        f = f[f["emerging"] >= 70]
    elif pick == "blue":
        f = f[f["ocean"] == "🟢 Xanh"]
    elif pick == "mvp":
        f = f[(f["mvp_weeks"] <= 6) & ~f["feas_flags"].fillna("").str.contains("⚠")]
    elif pick == "soft":
        f = f[f["launch"] == "Soft launch"]
    elif pick == "now":
        f = f[f["action"] == "Nghiên cứu ngay"]
    elif pick == "chart":
        f = f[(f["rank_up"].fillna(0) >= 10) | f["new_in_chart"].astype(bool)]
    st.caption(f"{CHIPS[pick][0].split(': ', 1)[-1]}: {CHIPS[pick][1]}")
    return f


def quick_filter(f, key):
    pick = chip_pick(key)
    return apply_chip(f, pick), pick


# ---------------------------------------------------------------- bảng + chi tiết bên phải

def picked_row(ev):
    """Dòng được bấm (bấm vào ô bất kỳ trên dòng), hoặc None."""
    sel = ev.selection if ev else None
    if not sel:
        return None
    cells = sel.get("cells") or []
    if cells:
        c = cells[0]
        return c[0] if isinstance(c, (list, tuple)) else c.get("row")
    rows = sel.get("rows") or []
    return rows[0] if rows else None


def master_detail(f, key, cols, table_cols, height=640):
    """Bảng bên trái; bấm vào một ô bất kỳ của dòng thì phân tích app hiện bên phải (không chuyển trang)."""
    left, right = st.columns([3, 2], gap="medium")
    show = f[[c for c in cols if c in f.columns] + ["app_id"]].reset_index(drop=True)
    with left:
        ev = st.dataframe(show, key=key, hide_index=True, width="stretch", height=height,
                          column_config={**table_cols, "app_id": None},
                          on_select="rerun", selection_mode="single-cell")
    r = picked_row(ev)
    sel = show.loc[r, "app_id"] if r is not None and r < len(show) else st.session_state.get(f"{key}_last")
    if sel is None or not (f["app_id"] == sel).any():
        sel = show["app_id"].iloc[0] if len(show) else None
    st.session_state[f"{key}_last"] = sel
    with right:
        if sel is None:
            st.caption("Không có app nào.")
        else:
            with st.container(border=True, height=height + 160):
                side_panel(f[f["app_id"] == sel].iloc[0], key)


def score_explain(a):
    import scoring
    if pd.isna(a.get("opportunity")):
        st.caption("Điểm Cơ hội chỉ tính cho app ≤ 1 năm, ≥ 10k cài.")
        return
    e = scoring.explain(a)
    st.dataframe(e, hide_index=True, width="stretch", column_config={
        "Trọng số": st.column_config.NumberColumn(format="percent"),
        "Giá trị (0–1)": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f")})
    st.caption(f"Độ phủ dữ liệu {a['coverage']:.0%} · độ tin cậy **{a['confidence']}** · công thức {scoring.VERSION}. "
               "Điểm chỉ tính trên các phần đã có dữ liệu. Độ tin cậy là ước lượng theo số ngày dữ liệu, số review, "
               "số đối thủ đã biết — không phải xác suất thành công.")


def _v(x, f="{:,.0f}", dash="–"):
    return f.format(x) if pd.notna(x) else dash


def side_panel(a, key):
    """Phân tích 1 app: đủ chỉ số để hiểu app mà không phải chuyển trang."""
    h = st.columns([1, 4], vertical_alignment="center")
    if a.get("icon"):
        h[0].image(a["icon"], width=64)
    h[1].markdown(f"**{a['title']}**  \n{a['developer']} · {'indie' if a['indie'] else 'studio lớn'}  \n"
                  f"{a['genre']} · {a['type']}")
    if st.button("Thêm vào thẻ ý tưởng + AI phân tích", key=f"{key}_addidea", type="primary", width="stretch",
                 icon=":material/lightbulb:"):
        save_idea(make_brief(a), a)
    b = st.columns(3)
    watch_button(b[0], "app", a["app_id"], a["title"], a, key)
    b[1].link_button("Play", a["url"], width="stretch", icon=":material/open_in_new:", help="Mở trên Google Play")
    if b[2].button("Đầy đủ", key=f"{key}_full", width="stretch", icon=":material/open_in_full:", help="Mở trang chi tiết đầy đủ"):
        st.session_state["app_id"] = a["app_id"]
        st.switch_page(st.session_state["_pages"]["detail"])

    m = st.columns(2)
    m[0].metric("Cơ hội", _v(a["opportunity"]), a.get("action") or None, delta_color="off",
                help="0–100. Chỉ tính cho app ≤ 1 năm, ≥ 10k cài")
    m[1].metric("Mới nổi", _v(a["emerging"]), help="0–100. Tốc độ cài so với các app ≤ 1 năm khác")
    m = st.columns(2)
    m[0].metric("Lượt cài", data.fmt(a["installs"]))
    m[1].metric("Cài/ngày", data.fmt(a["per_day"]), help=f"Tính {a['basis']}")
    m = st.columns(2)
    m[0].metric("Điểm sao", _v(a["score"], "{:.2f}★"), f"{data.fmt(a['ratings'])} lượt", delta_color="off")
    m[1].metric("Doanh thu thô/tháng", ("$" + data.fmt(a["rev_month"])) if pd.notna(a["rev_month"]) else "–", help="Ước tính rất thô từ cài/ngày × giá trị mỗi lượt cài")

    facts = {
        "Ra mắt": f"{a['released']:%d/%m/%Y} ({int(a['age_days'])} ngày)" if pd.notna(a["released"]) else "không rõ",
        "Kiếm tiền": a["monetization"] or "–",
        "MVP 1 người": f"{a['mvp']} (độ khó {a['difficulty']:.1f}/5)" if pd.notna(a.get("difficulty")) else a["mvp"],
        "Cạnh tranh": f"{a['ocean']} · {int(a['comp_n'])} đối thủ, {int(a['comp_big'])} mạnh"
                      + (f" · lớn nhất {a['comp_leader']}" if a.get("comp_leader") else ""),
        "Tin cậy": f"{a.get('confidence') or '–'} (độ phủ dữ liệu {a['coverage']:.0%})" if pd.notna(a.get("coverage")) else "–",
    }
    if a.get("launch"):
        facts["Phát hành"] = f"{a['launch']}" + (f" ({a['live_countries']})" if a.get("live_countries") else "")
    if pd.notna(a.get("best_rank")):
        up = a.get("rank_up")
        facts["Top chart"] = f"{a['chart_where']}" + (f" · {up:+.0f} bậc" if pd.notna(up) else "") \
            + (" · mới vào" if a.get("new_in_chart") is True else "")
    if pd.notna(a.get("r7")):
        facts["Đánh giá mới"] = f"~{a['r7']:,.0f}/ngày"
    if a.get("feas_flags"):
        facts["Vừa sức"] = a["feas_flags"]
    st.html("<table style='width:100%;font-size:13px;border-collapse:collapse'>" + "".join(
        f"<tr><td style='opacity:.65;padding:3px 10px 3px 0;vertical-align:top;white-space:nowrap'>{k}</td>"
        f"<td style='padding:3px 0'>{v}</td></tr>" for k, v in facts.items()) + "</table>")
    if a.get("warn"):
        st.warning(a["warn"])
    if a.get("summary"):
        st.caption(a["summary"])

    t0, t1, t2, t3, t4, t5 = st.tabs(["Tăng trưởng", "Điểm số", "Điểm đau", "Đối thủ", "Brief", "Mô tả"])
    with t0:
        growth_charts(a["app_id"], key)
    with t1:
        score_explain(a)
    with t2:
        rv = data.reviews()
        rv = rv[rv["app_id"] == a["app_id"]]
        if rv.empty:
            st.caption("Chưa đọc review của app này.")
        else:
            pain_bars(rv)
        if st.button("Đọc review 1–3★ (+5★)", key=f"{key}_rv", icon=":material/reviews:"):
            mine_reviews(a["app_id"], a["title"])
    with t3:
        rel = data.related(a["app_id"])
        df = data.apps()
        r = df[df["app_id"].isin(rel["app_id"])].sort_values("installs", ascending=False)
        st.caption(f"{len(r)} app tương tự / cùng nhà phát triển đã có trong dữ liệu")
        st.dataframe(r[["icon", "title", "installs", "per_day", "score"]].head(30), hide_index=True, width="stretch",
                     column_config={"icon": st.column_config.ImageColumn("", width="small"), "title": "App",
                                    "installs": st.column_config.NumberColumn("Lượt cài", format="compact"),
                                    "per_day": st.column_config.NumberColumn("Cài/ngày", format="compact"),
                                    "score": st.column_config.NumberColumn("★", format="%.2f")})
    with t4:
        studio(a, key, compact=True)
    with t5:
        st.text(data.description(a["app_id"]) or "Chưa có mô tả.")


def growth_charts(app_id, key):
    import json as _j
    hist = data.history(app_id)
    if len(hist) >= 2:
        fig = px.line(hist, x="day", y="installs", markers=True, height=200, labels={"day": "", "installs": "Lượt cài"})
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch", key=f"{key}_hist")
    else:
        st.caption("Mới có 1 ngày dữ liệu — biểu đồ lượt cài theo ngày sẽ có khi tool chạy thêm.")
    try:
        hs = _j.loads(hist["histogram"].iloc[-1]) or []
    except (TypeError, ValueError, IndexError, KeyError):
        hs = []
    if hs:
        tot = sum(x or 0 for x in hs) or 1
        hd = pd.DataFrame({"sao": ["1★", "2★", "3★", "4★", "5★"], "%": [(x or 0) / tot for x in hs]})
        fig = px.bar(hd, x="%", y="sao", orientation="h", text=hd["%"].map("{:.0%}".format), height=200,
                     labels={"sao": "", "%": ""}, color="sao",
                     color_discrete_sequence=["#e5484d", "#e8833a", "#e8c13a", "#8cc152", "#3aa757"])
        fig.update_layout(showlegend=False, xaxis_tickformat=".0%", margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch", key=f"{key}_stars")
        st.caption(f"Phân bố sao · 1–2★ chiếm {(sum(hd['%'][:2])):.0%}")


def watch_button(col, kind, ref, title, row, key):
    on = data.watched(kind, ref)
    if col.button("★ Bỏ theo dõi" if on else "☆ Theo dõi", key=f"{key}_w_{ref}", width="stretch"):
        if on:
            data.unwatch(kind, ref)
        elif kind == "app":
            data.watch(kind, ref, title, row.get("installs"), row.get("ratings"), row.get("score"), row.get("opportunity"))
        else:
            data.watch(kind, ref, title, value=row.get("score"))
        st.rerun()


# ---------------------------------------------------------------- điểm đau

def pain_bars(rv, examples=True):
    import niches
    p = niches.pains(rv)
    span = ""
    if rv["created"].notna().any():
        span = f", {rv['created'].min():%d/%m/%Y} – {rv['created'].max():%d/%m/%Y}"
    st.caption(f"Mẫu: {len(rv)} review 1–3★ mới nhất{span}. % = số review nhắc vấn đề / {len(rv)} "
               "(1 review có thể nhắc nhiều vấn đề).")
    if p.empty:
        st.caption("Không phân loại được review nào.")
        return p
    for _, x in p.iterrows():
        st.progress(float(x["share"]), text=f"{x['pain']} — {x['share']:.0%} ({x['count']} review)")
        if examples:
            with st.expander("Ví dụ"):
                for e in x["examples"]:
                    st.markdown(f"> {e}")
    return p


def mine_reviews(app_id, title, per_star=100, praise=50):
    import db
    from sources import playreviews
    con = data.write_con()
    with st.spinner("Đang đọc review trên Google Play…"):
        items = playreviews.fetch_sample(app_id, per_star, praise)
        n = db.add_signals(con, playreviews.to_rows(app_id, title, items))
    con.close()
    data.reviews.clear()
    st.toast(f"Đã đọc {len(items)} review ({n} review mới)")
    st.rerun()


# ---------------------------------------------------------------- Idea Studio

def studio(target, key, compact=False, apps=None, keywords=None):
    """Brief MVP + prompt vibe code + tải Markdown + lưu thành thẻ ý tưởng."""
    import brief
    b = make_brief(target, apps, keywords)
    md = brief.to_markdown(b)
    prompt = brief.to_prompt(b)
    if not compact:
        st.markdown(md)
    st.markdown("**Prompt vibe code** (bấm biểu tượng sao chép ở góc khung):")
    st.code(prompt, language="markdown", height=220 if compact else 380)
    c = st.columns(2)
    slug = re.sub(r"[^a-z0-9]+", "-", b["title"].lower()).strip("-")[:40] or "brief"
    c[0].download_button("Tải Markdown", md.encode("utf-8"), f"brief-{slug}.md", "text/markdown",
                         key=f"{key}_md", width="stretch")
    if c[1].button("Lưu thành thẻ ý tưởng", key=f"{key}_idea", width="stretch", icon=":material/lightbulb:"):
        save_idea(b, target)
    if compact:
        with st.expander("Xem bản brief đầy đủ"):
            st.markdown(md)


def make_brief(target, apps=None, keywords=None):
    import brief
    df = data.apps()
    is_niche = "niche" in target.index
    if apps is None:
        if is_niche:
            apps = df[df["app_id"].isin(target["app_ids"])]
        else:
            rel = data.related(target["app_id"])
            nk = target.get("niche_key")
            same = df["niche_key"] == nk if pd.notna(nk) else False
            apps = df[(df["app_id"].isin(rel["app_id"]) | same | (df["app_id"] == target["app_id"]))
                      & (df["installs"] >= 10_000) & (df["genre"] == target["genre"])]
    rv = data.reviews()
    rv = rv[rv["app_id"].isin(apps["app_id"].head(30).tolist() + ([] if is_niche else [target["app_id"]]))]
    import niches
    p = niches.pains(rv) if len(rv) else None
    return brief.build(target, apps, p, len(rv), keywords)


def save_idea(b, target):
    import db
    sc = b.get("score")
    app_id = None if "niche" in target.index else target.get("app_id")
    idea_id = data.add_idea({
        "day": db.today(), "origin": "brief", "title": b["title"], "one_liner": f"Từ {b['source']}",
        "problem": b["problem"], "target_user": b["persona"], "category": b["genre"],
        "keywords": json.dumps(b["aso_keywords"], ensure_ascii=False),
        "mvp": json.dumps(b["mvp_features"], ensure_ascii=False),
        "monetization": "; ".join(b["monetization"]), "differentiation": "; ".join(b["differentiation"]),
        "build_difficulty": int(round(float(target.get("difficulty") or 2.5))),
        "competitors": json.dumps([{**c, "store": "Google Play"} for c in b["competitors"]], ensure_ascii=False,
                                  default=str),
        "score": None if sc is None or pd.isna(sc) else float(sc),
        "report": json.dumps({"summary": " ".join(b["observations"]), "gaps": b["differentiation"],
                              "risks": b["risks"], "brief": b, "app_id": app_id}, ensure_ascii=False, default=str),
        "status": "lưu",
    })
    st.toast("Đã lưu thành thẻ ý tưởng (trang Thẻ ý tưởng)")
    if app_id:
        run_ai(idea_id, app_id, _metrics(target))


def _metrics(a):
    keys = ["opportunity", "emerging", "per_day", "installs", "score", "ratings", "age_days", "ocean", "comp_n",
            "comp_big", "comp_leader", "monetization", "mvp", "feas_flags", "chart_where", "confidence"]
    return {k: (None if pd.isna(a.get(k)) else a.get(k)) if not isinstance(a.get(k), str) else a.get(k)
            for k in keys if k in a.index}


def run_ai(idea_id, app_id, metrics=None):
    """AI phân tích app rồi ghi vào thẻ ý tưởng. Lỗi (thiếu khóa, hết ngân sách) ghi lại để thẻ hiện lý do."""
    import anthropic
    import appai
    import ideas
    df = data.ideas_df()
    row = df[df["id"] == idea_id]
    rep = dict(row.iloc[0]["report"] or {}) if len(row) else {}
    with st.status(f"AI đang phân tích app (Claude {appai.MODEL}, ~30–90 giây)…", expanded=False) as s:
        try:
            rep["ai"] = appai.analyze(app_id, metrics)
            rep.pop("ai_error", None)
            s.update(label="AI đã phân tích xong", state="complete")
        except anthropic.AuthenticationError:
            rep["ai_error"] = "Chưa có khóa Claude trên máy này (xem hướng dẫn ở trang Cài đặt & nguồn)."
        except ideas.BudgetExceeded as e:
            rep["ai_error"] = str(e)
        except Exception as e:
            if "credit balance is too low" in str(e):
                rep["ai_error"] = ("Tài khoản Claude Console chưa có credit API (gói Pro không kèm). Dùng mục "
                                   "\"Phân tích bằng gói claude.ai\" bên dưới, hoặc nạp credit ở platform.claude.com.")
            elif "authentication" in str(e).lower() or "api_key" in str(e):
                rep["ai_error"] = "Chưa có khóa Claude trên máy này (xem hướng dẫn ở trang Cài đặt & nguồn)."
            else:
                rep["ai_error"] = f"{type(e).__name__}: {str(e)[:300]}"
        if rep.get("ai_error"):
            s.update(label="Chưa phân tích được: " + rep["ai_error"], state="error")
    rep["app_id"] = app_id
    data.update_idea(int(idea_id), report=json.dumps(rep, ensure_ascii=False, default=str))


def _items(xs):
    out = []
    for x in xs or []:
        out.append(f"- **{x['point']}** — {x['why']}" if isinstance(x, dict) else f"- {x}")
    return "\n".join(out) or "–"


def manual_box(r, rep, app_id, key, open_=False):
    """Cách 2: copy prompt sang claude.ai (dùng gói Pro), dán kết quả về thẻ."""
    import appai
    k = f"{key}_man_{r['id']}"
    with st.expander("Phân tích bằng gói claude.ai của bạn (không tốn credit API)", expanded=open_,
                     icon=":material/content_copy:"):
        st.markdown("1. Bấm **Tạo prompt** → bấm biểu tượng sao chép ở góc khung.  \n"
                    "2. Mở **claude.ai**, dán vào cuộc chat mới (nên kèm vài ảnh màn hình app nếu Claude "
                    "không mở được link ảnh) và gửi.  \n"
                    "3. Bấm nút **Copy** dưới câu trả lời của Claude → dán vào ô bên dưới → **Lưu vào thẻ**.")
        c = st.columns(2)
        if c[0].button("Tạo prompt", key=f"{k}_mk", icon=":material/auto_awesome:", width="stretch"):
            with st.spinner("Đang gom ảnh, mô tả, review, đối thủ…"):
                st.session_state[k] = appai.manual_prompt(app_id)
        c[1].link_button("Mở claude.ai", "https://claude.ai/new", icon=":material/open_in_new:", width="stretch")
        got = st.session_state.get(k)
        if got:
            st.code(got[0], language="markdown", height=200)
            st.caption(f"{len(got[0]):,} ký tự · {len(got[1])} link ảnh màn hình")
        txt = st.text_area("Dán câu trả lời của Claude vào đây", key=f"{k}_txt", height=140,
                           placeholder="{ \"verdict\": \"…\", … }")
        if st.button("Lưu vào thẻ", key=f"{k}_save", type="primary", icon=":material/save:",
                     disabled=not txt.strip()):
            shots, links = (got[1], got[2]) if got else ([], appai.links_only(app_id))
            try:
                rep["ai"] = appai.parse_manual(txt, app_id, shots, links)
            except Exception as e:
                st.error(f"Chưa lưu được: {e}")
                return
            rep.pop("ai_error", None)
            rep["app_id"] = app_id
            data.update_idea(int(r["id"]), report=json.dumps(rep, ensure_ascii=False, default=str))
            st.session_state.pop(k, None)
            st.toast("Đã lưu phân tích vào thẻ")
            st.rerun()


def mockup_box(r, rep, app_id, key):
    """Mockup giao diện cho bản của mình: copy prompt sang claude.ai, dán HTML về, xem ngay trên thẻ."""
    import base64
    import appai
    k = f"{key}_mock_{r['id']}"
    mk = rep.get("mockup") or {}
    with st.expander("Mockup giao diện" + (f" · đã lưu {mk.get('made', '')}" if mk else ""), expanded=False,
                     icon=":material/phone_iphone:"):
        if mk.get("html"):
            # data: URL → iframe khác origin: HTML do AI viết không đọc/điều khiển được dashboard
            b64 = base64.b64encode(mk["html"].encode("utf-8")).decode()
            st.iframe(f"data:text/html;charset=utf-8;base64,{b64}", height=820)
            c = st.columns(2)
            c[0].download_button("Tải file HTML", mk["html"].encode("utf-8"), f"mockup-{r['id']}.html", "text/html",
                                 key=f"{k}_dl", width="stretch", icon=":material/download:")
            if c[1].button("Xóa mockup", key=f"{k}_del", width="stretch", icon=":material/delete:"):
                rep.pop("mockup", None)
                data.update_idea(int(r["id"]), report=json.dumps(rep, ensure_ascii=False, default=str))
                st.rerun()
            st.markdown("---")
            st.caption("Làm mockup mới (thay bản đang lưu):")
        st.markdown("1. Bấm **Tạo prompt mockup** → sao chép.  \n"
                    "2. Dán vào **claude.ai** (chat mới); Claude dựng mockup dạng artifact — xem, nhờ chỉnh tới khi ưng.  \n"
                    "3. Copy toàn bộ HTML của artifact → dán vào ô dưới → **Lưu mockup**.")
        if not rep.get("ai"):
            st.caption("Mẹo: phân tích AI trước thì mockup sẽ áp dụng luôn các góp ý UI/UX và MVP.")
        c = st.columns(2)
        if c[0].button("Tạo prompt mockup", key=f"{k}_mk", icon=":material/draw:", width="stretch"):
            with st.spinner("Đang lấy ảnh và mô tả app…"):
                st.session_state[k] = appai.mockup_prompt(app_id, dict(r), rep.get("ai"))
        c[1].link_button("Mở claude.ai", "https://claude.ai/new", icon=":material/open_in_new:", width="stretch")
        if st.session_state.get(k):
            st.code(st.session_state[k], language="markdown", height=200)
        txt = st.text_area("Dán HTML mockup vào đây", key=f"{k}_txt", height=120,
                           placeholder="<!DOCTYPE html> …  hoặc cả khối ```html …```")
        if st.button("Lưu mockup", key=f"{k}_save", type="primary", icon=":material/save:", disabled=not txt.strip()):
            try:
                html = appai.parse_mockup(txt)
            except ValueError as e:
                st.error(str(e))
                return
            from datetime import datetime
            rep["mockup"] = {"html": html, "made": datetime.now().strftime("%d/%m %H:%M")}
            rep["app_id"] = app_id
            data.update_idea(int(r["id"]), report=json.dumps(rep, ensure_ascii=False, default=str))
            st.session_state.pop(k, None)
            st.toast("Đã lưu mockup vào thẻ")
            st.rerun()


def idea_app_id(r):
    """App gốc của thẻ: report.app_id, hoặc tìm theo tên trong 'Từ app …' của thẻ cũ."""
    rep = r["report"] or {}
    aid = rep.get("app_id") or (rep.get("brief") or {}).get("app_id")
    if aid:
        return aid
    src = (rep.get("brief") or {}).get("source") or r.get("one_liner") or ""
    m = re.match(r"^(?:Từ\s+)?app\s+(.+)$", src.strip(), re.I)
    return data.app_ids_by_title().get(m.group(1).strip()) if m else None


def ai_section(r, key):
    """Phần AI phân tích trong thẻ ý tưởng."""
    rep = r["report"] or {}
    app_id = idea_app_id(r)
    if not app_id:
        return
    ai = rep.get("ai")
    head = st.columns([5, 2])
    head[0].markdown("##### Phân tích AI" + (f" · {ai['verdict'][:80]}" if ai else ""))
    import appai
    label = "Phân tích lại" if ai else "Phân tích bằng AI"
    if head[1].button(label, key=f"{key}_ai_{r['id']}", icon=":material/auto_awesome:", width="stretch",
                      help=f"Dùng {appai.MODEL}; ước tính 0,1–0,2 USD mỗi lần, tính vào trần chi phí tháng"):
        run_ai(int(r["id"]), app_id)
        st.rerun()
    manual_box(r, rep, app_id, key, open_=not ai)
    mockup_box(r, rep, app_id, key)
    if not ai:
        st.caption(rep.get("ai_error") or "Chưa phân tích. Dùng mục gói claude.ai ở trên (miễn phí), hoặc nút "
                   "Phân tích bằng AI nếu tài khoản Console có credit API.")
        links = appai.links_only(app_id)
    else:
        links = ai.get("ad_links") or {}
        st.markdown(f"**Kết luận:** {ai['verdict']}")
        st.caption(f"{ai['model']} · {ai['made']} · đọc {len(ai.get('screens') or [])} ảnh màn hình. "
                   "Đây là phân tích của AI, cần tự kiểm chứng trước khi quyết định.")
        t = st.tabs(["Tổng quan", "Hướng làm & cải tiến", "Làm bản của bạn", "UI / UX", "Kiếm tiền & quảng cáo",
                     "ASO & bước tiếp"])
        with t[0]:
            st.markdown(ai["summary"])
            st.markdown(f"**Vòng lặp sử dụng:** {ai['core_loop']}")
            a, b = st.columns(2)
            a.markdown("**Điểm mạnh**\n" + _items(ai["strengths"]))
            b.markdown("**Điểm yếu (từ review)**\n" + _items(ai["weaknesses"]))
        with t[1]:
            st.markdown("**Hướng làm / định vị**\n" + _items(ai["direction"]))
            st.markdown("**Cải thiện so với app gốc**\n" + _items(ai["improvements"]))
            st.markdown("**Nên bổ sung**\n" + _items(ai["additions"]))
        with t[2]:
            a, b = st.columns(2)
            a.markdown("**Các bước làm**\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(ai["clone_plan"], 1)))
            b.markdown("**Tính năng MVP**\n" + _items(ai["mvp_features"]))
            st.warning("**Không sao chép:** " + "; ".join(ai["avoid_copying"]))
        with t[3]:
            if ai.get("screens"):
                st.image(ai["screens"][:6], width=110)
            a, b = st.columns(2)
            a.markdown("**UI (giao diện)**\n" + _items(ai["ui"]))
            b.markdown("**UX (trải nghiệm)**\n" + _items(ai["ux"]))
        with t[4]:
            st.markdown("**Kiếm tiền**\n" + _items(ai["monetization"]))
            st.markdown("**Góc quảng cáo nên thử** (AI đề xuất, không phải quảng cáo app đang chạy)\n"
                        + _items(ai["ad_angles"]))
        with t[5]:
            st.markdown("**Từ khóa / ASO:** " + ", ".join(ai["aso"]))
            st.markdown("**Rủi ro**\n" + _items(ai["risks"]))
            st.markdown("**Bước tiếp theo**\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(ai["next_steps"], 1)))
    if links:
        st.markdown("**Quảng cáo app này đang chạy** — mở thư viện quảng cáo công khai, đã điền sẵn tên app:")
        c = st.columns(len(links))
        for col, (name, url) in zip(c, links.items()):
            col.link_button(name, url, width="stretch", icon=":material/campaign:",
                            help={"Meta Ads": "Meta Ad Library — Facebook, Instagram",
                                  "TikTok Ads": "TikTok Creative Center — top ads",
                                  "Google Ads": "Google Ads Transparency Center"}.get(name))


# ---------------------------------------------------------------- trang Review Miner

def parse_app_id(text):
    text = (text or "").strip()
    m = re.search(r"[?&]id=([\w.]+)", text)
    if m:
        return m.group(1)
    return text if re.fullmatch(r"[A-Za-z][\w]*(\.[\w]+)+", text) else None


def page_miner():
    ui.title("Review Miner")
    st.caption("Dán link Google Play (hoặc mã app). Tool đọc tối đa 100 review mới nhất cho mỗi mức 1★, 2★, 3★ "
               "và 50 review 5★ để biết người dùng chê gì, khen gì, rồi gợi ý hướng làm khác. Không cần khóa Claude.")
    with st.form("miner"):
        c = st.columns([5, 1.2, 1.2])
        link = c[0].text_input("Link Google Play / mã app",
                               placeholder="https://play.google.com/store/apps/details?id=com.example.app")
        per = c[1].number_input("Review/mức sao", 20, 200, 100, 20)
        go = c[2].form_submit_button("Đọc review", type="primary", width="stretch")
    app_id = parse_app_id(link) if link else st.session_state.get("miner_app")
    if link and not app_id:
        st.error("Không nhận ra mã app trong link.")
        return
    if go and app_id:
        ensure_app(app_id)
        title = data.apps().set_index("app_id")["title"].get(app_id, app_id)
        st.session_state["miner_app"] = app_id
        mine_reviews(app_id, title, int(per), 50)
    if not app_id:
        done = data.reviews(max_star=None).groupby("app_id").size()
        if len(done):
            df = data.apps()
            recent = df[df["app_id"].isin(done.index)].assign(n=lambda d: d["app_id"].map(done))
            st.markdown("**App đã đọc review** (chọn để xem lại)")
            pick = st.selectbox("App", recent.sort_values("n", ascending=False)["app_id"],
                                format_func=lambda i: f"{recent.set_index('app_id').loc[i, 'title']} "
                                                      f"({recent.set_index('app_id').loc[i, 'n']} review)",
                                index=None)
            if pick:
                st.session_state["miner_app"] = pick
                st.rerun()
        return
    show_mined(app_id)


def ensure_app(app_id):
    """App chưa có trong dữ liệu thì lấy chi tiết từ Google Play."""
    if (data.apps()["app_id"] == app_id).any():
        return
    import collect
    import db
    con = data.write_con()
    with st.spinner("App chưa có trong dữ liệu — đang lấy thông tin…"):
        d, links = collect.fetch_detail(app_id)
        rel = collect.parse_released(d.get("released"))
        db.upsert_app(con, d, rel.isoformat() if rel else None, "miner", 0)
        db.insert_snapshot(con, d)
        db.add_related(con, app_id, links, "related")
        con.commit()
    con.close()
    st.cache_data.clear()


def show_mined(app_id):
    df = data.apps()
    allr = data.reviews(max_star=None)
    allr = allr[allr["app_id"] == app_id]
    row = df[df["app_id"] == app_id]
    name = row["title"].iloc[0] if len(row) else app_id
    st.subheader(name)
    if allr.empty:
        st.info("Chưa đọc review của app này. Bấm **Đọc review**.")
        return
    low = allr[allr["stars"] <= 3]
    high = allr[allr["stars"] >= 4]
    m = st.columns(5)
    for i, s in enumerate((1, 2, 3, 5)):
        m[i].metric(f"Review {s}★ đã đọc", int((allr["stars"] == s).sum()))
    m[4].metric("Ngày đọc gần nhất", str(allr["fetched_day"].max()))
    left, right = st.columns([3, 2])
    with left:
        st.markdown("##### 😡 Người dùng chê gì (1–3★)")
        p = pain_bars(low)
        by_star = []
        import niches
        for s in (1, 2, 3):
            part = low[low["stars"] == s]
            if len(part):
                ps = niches.pains(part)
                for _, x in ps.iterrows():
                    by_star.append({"sao": f"{s}★", "vấn đề": x["pain"], "%": x["share"]})
        if by_star:
            st.plotly_chart(px.bar(pd.DataFrame(by_star), x="%", y="vấn đề", color="sao", barmode="group",
                                   orientation="h", height=360, labels={"vấn đề": ""},
                                   color_discrete_sequence=["#e5484d", "#e8833a", "#e8c13a"])
                            .update_layout(xaxis_tickformat=".0%"), width="stretch")
    with right:
        st.markdown("##### 💡 Hướng làm khác")
        import niches
        if p is not None and not p.empty:
            for _, x in p.head(4).iterrows():
                st.markdown(f"- **{niches.FIX[x['pain']]}** — vì {x['share']:.0%} review chê {x['pain'].lower()}")
        st.markdown("##### 😊 Người dùng khen gì (5★)")
        if high.empty:
            st.caption("Chưa có review 5★.")
        else:
            words = (high["text"].str.lower().str.findall(r"[a-z]{4,}").explode()
                     .loc[lambda s: ~s.isin(PRAISE_STOP)].value_counts().head(12))
            st.caption("Từ hay gặp: " + ", ".join(f"{w} ({c})" for w, c in words.items()))
            for t in high.sort_values("thumbs", ascending=False)["text"].head(4):
                st.markdown(f"> {str(t)[:220]}")
        st.markdown("##### ⚠️ Giới hạn của mẫu")
        st.caption("Chỉ là review **mới nhất** theo từng mức sao (tối đa số bạn chọn), tiếng Anh, thị trường Mỹ — "
                   "không đại diện cho toàn bộ người dùng. Người hài lòng ít viết review hơn người bực. "
                   "Phân loại vấn đề bằng từ khóa nên có thể sót / nhầm; hãy đọc các ví dụ.")
    with st.expander("Toàn bộ review đã đọc"):
        st.dataframe(allr[["stars", "text", "thumbs", "created"]].sort_values("stars"), hide_index=True,
                     width="stretch", height=400, column_config={
                         "stars": "★", "text": st.column_config.TextColumn("Nội dung", width="large"),
                         "thumbs": "Hữu ích", "created": st.column_config.DatetimeColumn("Ngày", format="DD/MM/YYYY")})
    if len(row):
        st.divider()
        st.markdown("##### 📝 Brief MVP & prompt vibe code")
        studio(row.iloc[0], "miner_studio", compact=True)


PRAISE_STOP = set("""this that with have very good great love like best nice just really app apps the and for you
your it's they them will when what would there their from been more much also only even some make makes easy
well thank thanks amazing awesome excellent work works using used game play time""".split())


# ---------------------------------------------------------------- trang Theo dõi

def page_watch():
    ui.title("Đang theo dõi")
    w = data.watchlist()
    if w.empty:
        st.info("Chưa theo dõi gì. Bấm **☆ Theo dõi** ở bảng chi tiết app (trang App mới nổi, Soft launch, Chi tiết app) "
                "hoặc ở trang Ngách.")
        return
    df = data.apps()
    wa = w[w["kind"] == "app"].merge(df, left_on="ref", right_on="app_id", how="left", suffixes=("_w", ""))
    if len(wa):
        st.subheader(f"App ({len(wa)})")
        wa["d_installs"] = wa["installs"] - wa["base_installs"]
        wa["d_ratings"] = wa["ratings"] - wa["base_ratings"]
        wa["d_score"] = wa["score"] - wa["base_score"]
        wa["d_opp"] = wa["opportunity"] - wa["base_value"]
        ev = st.dataframe(
            wa[["icon", "title", "added_day", "installs", "d_installs", "per_day", "ratings", "d_ratings", "score",
                "d_score", "opportunity", "d_opp", "confidence", "ocean", "launch", "url", "ref"]],
            hide_index=True, width="stretch", on_select="rerun", selection_mode="single-cell", key="watch_apps",
            column_config={
                "icon": st.column_config.ImageColumn("", width="small"), "title": "App", "added_day": "Theo dõi từ",
                "installs": st.column_config.NumberColumn("Lượt cài", format="localized"),
                "d_installs": st.column_config.NumberColumn("+ cài từ lúc theo dõi", format="localized"),
                "per_day": st.column_config.NumberColumn("Cài/ngày", format="localized"),
                "ratings": st.column_config.NumberColumn("Đánh giá", format="compact"),
                "d_ratings": st.column_config.NumberColumn("+ đánh giá", format="localized"),
                "score": st.column_config.NumberColumn("★", format="%.2f"),
                "d_score": st.column_config.NumberColumn("Δ★", format="%+.2f"),
                "opportunity": st.column_config.ProgressColumn("Cơ hội", format="%d", min_value=0, max_value=100),
                "d_opp": st.column_config.NumberColumn("Δ điểm", format="%+d"),
                "confidence": "Tin cậy", "ocean": "Đại dương", "launch": "Phát hành",
                "url": st.column_config.LinkColumn("Play", display_text="mở"), "ref": None})
        rows = [r] if (r := picked_row(ev)) is not None else []
        if rows:
            r = wa.iloc[rows[0]]
            c = st.columns(3)
            if c[0].button("Mở chi tiết"):
                st.session_state["app_id"] = r["ref"]
                st.switch_page(st.session_state["_pages"]["detail"])
            if c[1].button("Bỏ theo dõi"):
                data.unwatch("app", r["ref"])
                st.rerun()
        st.caption("Số thay đổi so với lúc bấm theo dõi; cập nhật sau mỗi lượt chạy hằng ngày.")
    wn = w[w["kind"] == "niche"]
    if len(wn):
        st.subheader(f"Ngách ({len(wn)})")
        n = data.niche_table()
        wn = wn.merge(n, left_on="ref", right_on="niche_key", how="left")
        wn["d_score"] = wn["score"] - wn["base_value"]
        ev = st.dataframe(wn[["title", "added_day", "score", "d_score", "n_apps", "n_growing", "new_per_day", "ref"]],
                          hide_index=True, width="stretch", on_select="rerun", selection_mode="single-cell",
                          key="watch_niches", column_config={
                              "title": "Ngách", "added_day": "Theo dõi từ",
                              "score": st.column_config.ProgressColumn("Điểm", format="%d", min_value=0, max_value=100),
                              "d_score": st.column_config.NumberColumn("Δ điểm", format="%+d"),
                              "n_apps": "Số app", "n_growing": "App mới đang tăng",
                              "new_per_day": st.column_config.NumberColumn("Cài/ngày app mới", format="localized"),
                              "ref": None})
        rows = [r] if (r := picked_row(ev)) is not None else []
        if rows:
            r = wn.iloc[rows[0]]
            c = st.columns(3)
            if c[0].button("Mở ngách"):
                st.session_state["niche_key"] = r["ref"]
                st.switch_page(st.session_state["_pages"]["niches"])
            if c[1].button("Bỏ theo dõi", key="un_n"):
                data.unwatch("niche", r["ref"])
                st.rerun()


# ---------------------------------------------------------------- trang Top chart

def _chart_df(store):
    try:
        df = data.q(f"""SELECT * FROM charts WHERE store = '{store}'
                        AND day >= (SELECT date(MAX(day), '-1 day') FROM charts WHERE store = '{store}')""")
    except Exception:
        return pd.DataFrame()
    return df


@st.cache_data(ttl=600)
def chart_table(store, country, chart, category):
    df = _chart_df(store)
    if df.empty:
        return df, None
    days = sorted(df["day"].unique())
    cur = df[(df["day"] == days[-1]) & (df["country"] == country) & (df["chart"] == chart)
             & (df["category"] == category)].copy()
    if len(days) > 1:
        prev = df[(df["day"] == days[-2]) & (df["country"] == country) & (df["chart"] == chart)
                  & (df["category"] == category)].set_index("app_id")["rank"]
        cur["prev"] = cur["app_id"].map(prev)
        cur["change"] = cur["prev"] - cur["rank"]
        cur["status"] = np.where(cur["prev"].isna(), "🆕 mới vào", np.where(cur["change"] > 0, "▲", np.where(
            cur["change"] < 0, "▼", "=")))
    else:
        cur["prev"], cur["change"], cur["status"] = np.nan, np.nan, ""
    return cur.sort_values("rank"), days[-1]


def page_charts():
    from sources import charts as ch
    ui.title("Top chart")
    st.caption("Top 200 mỗi chart, thu mỗi ngày. Google Play: Top miễn phí / Doanh thu cao theo danh mục. "
               "App Store: RSS công khai của Apple. Cột **Đổi hạng** so với lần thu trước (cần ≥ 2 ngày).")
    t1, t2, t3 = st.tabs([":material/shop: Google Play", ":material/phone_iphone: App Store", ":material/compare_arrows: Hit iPhone chưa có Android"])
    with t1:
        with st.container(border=True):
            c = st.columns([2, 2, 3])
            with c[0]:
                cc = ui.seg("Quốc gia", [x for x, _ in __import__("config").COUNTRIES], "pc_cc", fmt=str.upper)
            with c[1]:
                chart = ui.seg("Chart", ch.PLAY_CHARTS, "pc_ch", fmt=ch.PLAY_CHARTS.get)
            with c[2]:
                sort = ui.seg("Xếp theo", ["Hạng", "Tăng hạng nhiều nhất", "App ≤ 1 năm trước"], "pc_sort")
            cats = ch.PLAY_CATS_ALL + (ch.PLAY_CATS_US if cc == "us" else [])
            cat = ui.one("Danh mục", cats, "pc_cat", fmt=lambda s: "Tất cả app" if s == "APPLICATION"
                         else s.replace("_", " ").title())
        cur, day = chart_table("play", cc, chart, cat)
        if cur is None or cur.empty:
            st.info("Chưa có dữ liệu chart. Lượt chạy hằng ngày sẽ thu (hoặc chạy `run_daily.py`).")
        else:
            apps = data.apps()
            full = apps.merge(cur[["app_id", "rank", "status", "change"]], on="app_id")
            missing = cur[~cur["app_id"].isin(apps["app_id"])]
            if sort == "Tăng hạng nhiều nhất":
                full = full.sort_values(["change", "rank"], ascending=[False, True], na_position="last")
            elif sort == "App ≤ 1 năm trước":
                full = full.assign(_n=full["age_days"] <= 365).sort_values(["_n", "rank"], ascending=[False, True])
            else:
                full = full.sort_values("rank")
            st.caption(f"Ngày {day} · {len(cur)} app ({len(missing)} app chưa có chi tiết — lượt chạy sau sẽ lấy) "
                       "· bấm 1 dòng để xem chi tiết bên phải")
            master_detail(full, "pc_table", ["rank", "status", "change", "icon", "title", "developer", "released",
                                             "installs", "per_day", "score", "opportunity", "ocean"],
                          CHART_COLS, height=640)
    with t2:
        with st.container(border=True):
            c = st.columns([2, 3, 1.4])
            with c[0]:
                cc = ui.seg("Quốc gia", [x for x, _ in __import__("config").COUNTRIES], "ic_cc", fmt=str.upper)
            with c[1]:
                chart = ui.seg("Chart", ch.IOS_CHARTS, "ic_ch", fmt=ch.IOS_CHARTS.get)
            with c[2]:
                g = ui.seg("Loại", ["ALL", "6014"], "ic_g", fmt=lambda x: "Tất cả" if x == "ALL" else "Game")
        cur, day = chart_table("ios", cc, chart, g)
        if cur is None or cur.empty:
            st.info("Chưa có dữ liệu chart App Store.")
        else:
            m = data.q("SELECT ios_id, android_id FROM ios_android")
            cur["android"] = cur["app_id"].map(m.set_index("ios_id")["android_id"]) if len(m) else None
            cur["has_android"] = np.where(cur["app_id"].isin(m["ios_id"]),
                                          np.where(cur["android"].notna(), "✅ có", "❌ chưa thấy"), "chưa kiểm tra")
            st.caption(f"Ngày {day} · {len(cur)} app")
            st.dataframe(cur[["rank", "status", "change", "icon", "title", "developer", "genre", "released",
                              "has_android", "url"]], hide_index=True, width="stretch", height=640,
                         column_config={**CHART_COLS, "genre": "Thể loại", "has_android": "Bản Android",
                                        "released": "Phát hành",
                                        "url": st.column_config.LinkColumn("App Store", display_text="mở")})
    with t3:
        ios_gap_view()


CHART_COLS = {
    "rank": st.column_config.NumberColumn("Hạng", format="%d", width="small"),
    "status": st.column_config.TextColumn("", width="small"),
    "change": st.column_config.NumberColumn("Đổi hạng", format="%+d", width="small"),
    "icon": st.column_config.ImageColumn("", width="small"),
    "title": st.column_config.TextColumn("App", width="medium"),
    "developer": "Nhà phát triển",
    "released": st.column_config.DateColumn("Phát hành", format="DD/MM/YYYY"),
    "installs": st.column_config.NumberColumn("Lượt cài", format="localized"),
    "per_day": st.column_config.NumberColumn("Cài/ngày", format="localized"),
    "score": st.column_config.NumberColumn("★", format="%.2f"),
    "opportunity": st.column_config.ProgressColumn("Cơ hội", format="%d", min_value=0, max_value=100),
    "ocean": "Đại dương",
}


def ios_gap_view():
    st.caption("App đang trong top chart App Store Mỹ (miễn phí / doanh thu cao / mới, cả app và game) mà tool **không tìm "
               "thấy bản Android** — trong dữ liệu sẵn có lẫn khi tìm theo tên trên Google Play. Đây là ứng viên để làm "
               "bản Android trước khi họ làm. Hãy tự kiểm tra lại: app có thể có trên Android dưới tên khác.")
    try:
        m = data.q("""SELECT m.ios_id, m.title, m.developer, m.android_id, m.method, m.checked,
                             MIN(c.rank) best_rank, GROUP_CONCAT(DISTINCT c.chart || ':' || c.category) charts,
                             MAX(c.genre) genre, MAX(c.icon) icon, MAX(c.url) url, MAX(c.released) released
                      FROM ios_android m JOIN charts c ON c.app_id = m.ios_id AND c.store = 'ios' AND c.country = 'us'
                       AND c.day = (SELECT MAX(day) FROM charts WHERE store = 'ios')
                      GROUP BY m.ios_id""")
    except Exception:
        m = pd.DataFrame()
    if m.empty:
        st.info("Chưa đối chiếu. Lượt chạy hằng ngày sẽ làm sau khi thu chart App Store.")
        return
    gap = m[m["android_id"].isna()].sort_values("best_rank")
    c = st.columns(3)
    c[0].metric("App iOS đã đối chiếu", len(m))
    c[1].metric("Có bản Android", int(m["android_id"].notna().sum()))
    c[2].metric("Chưa thấy bản Android", len(gap))
    games = c[0].radio("Loại", ["Tất cả", "App", "Game"], horizontal=True, key="gap_kind")
    if not c[1].checkbox("Gồm cả chart \"Mới\"", False, key="gap_new",
                         help="Chart Mới của Apple xếp theo độ mới, không theo độ hot — hầu hết là app indie vừa ra"):
        gap = gap[gap["charts"].str.contains("topfree|topgrossing")]
    if games == "Game":
        gap = gap[gap["genre"] == "Games"]
    elif games == "App":
        gap = gap[gap["genre"] != "Games"]
    gap["charts"] = gap["charts"].str.replace("topfreeapplications", "free").str.replace(
        "topgrossingapplications", "grossing").str.replace("newfreeapplications", "new").str.replace(":ALL", "") \
        .str.replace(":6014", " game")
    gap["play_search"] = "https://play.google.com/store/search?c=apps&q=" + gap["title"].map(
        lambda t: __import__("urllib.parse").parse.quote(t))
    st.dataframe(gap[["best_rank", "icon", "title", "developer", "genre", "released", "charts", "url", "play_search"]],
                 hide_index=True, width="stretch", height=620, column_config={
                     "best_rank": st.column_config.NumberColumn("Hạng tốt nhất", format="%d"),
                     "icon": st.column_config.ImageColumn("", width="small"), "title": "App iOS",
                     "developer": "Nhà phát triển", "genre": "Thể loại",
                     "released": st.column_config.DateColumn("Phát hành", format="DD/MM/YYYY"),
                     "charts": "Có trong chart", "url": st.column_config.LinkColumn("App Store", display_text="mở"),
                     "play_search": st.column_config.LinkColumn("Kiểm tra trên Play", display_text="tìm")})


# ---------------------------------------------------------------- Google Trends

def trends_box(keywords, key):
    from sources import trends
    kws = [k for k in keywords if k][:5]
    if not kws:
        return
    st.markdown(f"[Mở trên Google Trends]({trends.link(kws)})")
    if st.button("Xem xu hướng 12 tháng (Google Trends)", key=f"{key}_tr"):
        try:
            rows = trends.interest(kws)
            df = pd.DataFrame(rows)
            df["date"] = pd.to_datetime(df["date"], unit="s")
            m = df.melt("date", var_name="từ khóa", value_name="quan tâm")
            st.plotly_chart(px.line(m, x="date", y="quan tâm", color="từ khóa", height=300,
                                    labels={"date": "", "quan tâm": "Mức quan tâm (0–100, tương đối)"}),
                            width="stretch")
            last, first = df[kws].tail(8).mean(), df[kws].head(8).mean()
            st.caption("So 2 tháng gần nhất với 2 tháng đầu kỳ: " + ", ".join(
                f"{k} {((last[k] / first[k] - 1) if first[k] else 0):+.0%}" for k in kws)
                + ". Số 0–100 là tương đối giữa các từ khóa, không phải lượt tìm kiếm.")
        except Exception as e:
            st.warning(f"Google Trends chưa trả dữ liệu ({type(e).__name__}) — Google hay chặn tạm (429). "
                       "Thử lại sau vài phút hoặc bấm link mở trang Google Trends.")


# ---------------------------------------------------------------- Cài đặt & nguồn dữ liệu

def page_settings():
    import db
    import ideas
    import scoring
    ui.title("Cài đặt & nguồn dữ liệu")
    con = data.write_con()

    st.subheader("Trọng số điểm Cơ hội")
    st.caption("Mặc định theo Master Plan (bản cho app). Tổng tự quy về 100%. Đổi xong bấm Lưu — mọi trang tính lại.")
    cur = scoring.get_weights(con)
    cols = st.columns(6)
    new = {k: cols[i].slider(scoring.LABELS[k], 0, 50, int(round(cur[k] * 100)), 5, key=f"w_{k}")
           for i, k in enumerate(scoring.WEIGHTS)}
    tot = sum(new.values()) or 1
    st.caption("Sau khi quy đổi: " + " · ".join(f"{scoring.LABELS[k]} {v / tot:.0%}" for k, v in new.items()))
    b = st.columns([1, 1, 5])
    if b[0].button("Lưu trọng số", type="primary"):
        db.set_setting(con, "weights", json.dumps({k: v / 100 for k, v in new.items()}))
        st.cache_data.clear()
        st.toast("Đã lưu, điểm sẽ tính lại")
        st.rerun()
    if b[1].button("Về mặc định"):
        con.execute("DELETE FROM settings WHERE key = 'weights'")
        con.commit()
        st.cache_data.clear()
        st.rerun()

    st.subheader("Chi phí Claude")
    spent, cap = ideas.month_cost(con), ideas.budget(con)
    c = st.columns([1, 1, 2])
    c[0].metric("Đã dùng tháng này", f"${spent:.3f}")
    c[1].metric("Trần / tháng", f"${cap:.2f}", f"{spent / cap:.0%} đã dùng" if cap else None, delta_color="off")
    newcap = c[2].number_input("Đổi trần (USD/tháng)", 0.0, 500.0, cap, 1.0)
    if newcap != cap and c[2].button("Lưu trần"):
        db.set_setting(con, "claude_budget", newcap)
        st.rerun()
    if cap and spent >= 0.8 * cap:
        st.warning("Đã dùng ≥ 80% ngân sách tháng." if spent < cap else
                   "Đã chạm trần — tool tạm dừng gọi Claude tới tháng sau (các phần khác vẫn chạy).")
    st.caption("Chi phí ước tính theo số token Claude báo về × giá niêm yết (Haiku $0,10 / $0,50 mỗi triệu token "
               "vào / ra). Số chính xác xem ở Claude Console.")
    u = data.q("SELECT * FROM llm_usage ORDER BY ts DESC LIMIT 200")
    if len(u):
        st.dataframe(u, hide_index=True, width="stretch", height=200, column_config={
            "ts": "Lúc", "purpose": "Việc", "model": "Model", "input_tokens": "Token vào",
            "output_tokens": "Token ra", "cost": st.column_config.NumberColumn("USD", format="$%.4f")})
    else:
        st.caption("Chưa gọi Claude lần nào.")

    st.subheader("Nguồn dữ liệu")
    sl = data.q("SELECT * FROM source_log ORDER BY ts DESC LIMIT 500")
    if sl.empty:
        st.caption("Chưa có nhật ký nguồn — sẽ có sau lượt chạy hằng ngày tới.")
    else:
        last = sl.groupby("source").agg(lan_cuoi=("ts", "first"), trang_thai=("status", "first"),
                                        so_ban_ghi=("records", "first"), giay=("seconds", "first"),
                                        loi=("error", "first")).reset_index()
        ok_last = sl[sl["status"] == "ok"].groupby("source")["ts"].first()
        last["ok_cuoi"] = last["source"].map(ok_last)
        st.dataframe(last, hide_index=True, width="stretch", column_config={
            "source": "Nguồn", "lan_cuoi": "Lần chạy cuối", "trang_thai": "Trạng thái", "so_ban_ghi": "Bản ghi",
            "giay": "Giây", "loi": "Lỗi", "ok_cuoi": "Thành công gần nhất"})
        with st.expander("Toàn bộ nhật ký"):
            st.dataframe(sl, hide_index=True, width="stretch")
    con.close()
