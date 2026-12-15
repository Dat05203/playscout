"""Trang Đề xuất làm: ngách nào hợp với 1 người vibe code và có tiền, trọng số chỉnh được."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import recommend as R
import ui
import v3

C = R.CRITERIA


@st.cache_data(ttl=3600, show_spinner="Đang chấm điểm các ngách…")
def table():
    return R.build(data.apps(), data.niche_table())


def _saved():
    con = data.write_con()
    try:
        return R.load_weights(con)
    finally:
        con.close()


def _set(w):
    for k in C:
        st.session_state[f"solo_w_{k}"] = int(w.get(k, 0))


def _apply_preset():
    p = st.session_state.get("solo_preset")
    if p in R.PRESETS:
        _set(R.PRESETS[p])


def weights_box():
    if "solo_w_demand" not in st.session_state:
        _set(_saved())
    with st.expander("⚖️ Trọng số chỉ tiêu: kéo để cân đối theo ý bạn", expanded=True):
        st.segmented_control("Bộ trọng số có sẵn", list(R.PRESETS), key="solo_preset", on_change=_apply_preset,
                             help="Chọn một bộ để điền nhanh các thanh trượt, rồi chỉnh tiếp tùy ý.")
        cols = st.columns(5, gap="medium")
        for i, (k, (name, desc, _)) in enumerate(C.items()):
            cols[i % 5].slider(name, 0, 30, key=f"solo_w_{k}", help=desc)
        w = {k: st.session_state[f"solo_w_{k}"] for k in C}
        tot = sum(w.values()) or 1
        st.caption("Tỷ trọng thực tế: " + " · ".join(f"{C[k][0]} {v / tot:.0%}" for k, v in w.items() if v)
                   + ". Thanh = 0 là bỏ qua chỉ tiêu đó.")
        b = st.columns([1, 1, 3])
        if b[0].button("Lưu làm mặc định", icon=":material/save:", width="stretch"):
            con = data.write_con()
            R.save_weights(con, w)
            con.close()
            st.toast("Đã lưu trọng số. Lần sau mở trang sẽ dùng bộ này.")
        if b[1].button("Về mặc định", icon=":material/restart_alt:", width="stretch"):
            _set(R.DEFAULT_WEIGHTS)
            st.rerun()
    return w


def page():
    ui.title("Đề xuất làm", "Ngách app/game hợp với 1 người vibe code và có tiềm năng kiếm tiền. "
                            "Kéo trọng số để cân đối các chỉ tiêu theo ưu tiên của bạn.")
    w = weights_box()
    n = table()
    if n.empty:
        st.info("Chưa có dữ liệu ngách. Chờ lần cập nhật dữ liệu hằng ngày.")
        return

    f = st.columns([2, 2, 2, 2])
    with f[0]:
        kind = ui.seg("Loại", ["App", "Game", "Tất cả"], "solo_kind")
    weeks = f[1].select_slider("MVP tối đa", [1, 2, 4, 6, 8, 12], value=6, format_func=lambda x: f"{x} tuần",
                               help="Ước tính thời gian làm bản đầu cho 1 người.")
    min_new = f[2].number_input("Số app mới tối thiểu", 0, 50, 2,
                                help="Ngách có ít app mới thì số doanh thu của app mới kém tin cậy.")
    with f[3]:
        st.write("")
        no_risk = st.toggle("Bỏ ngách rủi ro chính sách", value=True,
                            help="Ẩn ngách có ≥ 30% app thuộc nhóm Google Play soi kỹ.")
        no_cost = st.toggle("Bỏ ngách tốn tiền server/AI", value=False,
                            help="Ẩn ngách có ≥ 30% app cần server, AI hay API trả tiền.")

    s = R.score(n, w)
    if kind != "Tất cả":
        s = s[s["type"] == kind]
    s = s[(s["mvp_weeks"] <= weeks) & (s["n_new"] >= min_new)]
    if no_risk:
        s = s[s["risk_share"] < 0.3]
    if no_cost:
        s = s[s["cost_share"] < 0.3]
    s = s.reset_index(drop=True)
    s.insert(0, "rank", range(1, len(s) + 1))
    if s.empty:
        st.warning("Không ngách nào qua bộ lọc. Nới bộ lọc ra nhé.")
        return

    show = s[["rank", "niche", "clone_title", "solo", "rev_new_med", "rev_new_top", "new_per_day", "n_growing", "mvp",
              "indie_inst", "iap_share", "cost_share"]]
    ev = st.dataframe(
        show, hide_index=True, width="stretch", height=420, key="solo_tbl", on_select="rerun",
        selection_mode="single-cell",
        column_config={
            "rank": st.column_config.NumberColumn("#", width="small"),
            "niche": st.column_config.TextColumn("Ngách", width="large"),
            "clone_title": st.column_config.TextColumn("Clone theo", width="medium",
                                                       help="App mẫu đáng clone nhất trong ngách (xem lý do ở dưới)"),
            "solo": st.column_config.ProgressColumn("Điểm", format="%d", min_value=0, max_value=100,
                                                    help="Theo trọng số bạn đang chọn"),
            "rev_new_med": st.column_config.NumberColumn("App mới kiếm/tháng", format="dollar",
                                                         help="Mức giữa của các app ≤ 1 năm (ước tính thô)"),
            "rev_new_top": st.column_config.NumberColumn("App mới tốt nhất", format="dollar"),
            "new_per_day": st.column_config.NumberColumn("Cài/ngày (app mới)", format="localized"),
            "n_growing": st.column_config.NumberColumn("App mới đang tăng"),
            "mvp": st.column_config.TextColumn("MVP"),
            "indie_inst": st.column_config.NumberColumn("Dev nhỏ chiếm", format="percent"),
            "iap_share": st.column_config.NumberColumn("Có IAP", format="percent"),
            "cost_share": st.column_config.NumberColumn("Cần server/AI", format="percent"),
        })
    st.caption(f"{len(s)} ngách · bấm vào một dòng để xem vì sao được đề xuất, app mẫu và cách kiếm tiền. "
               "Doanh thu là ước tính thô từ lượt cài, chỉ để so sánh giữa các ngách.")

    r = v3.picked_row(ev)
    key = s.loc[r, "niche_key"] if r is not None and r < len(s) else st.session_state.get("solo_last")
    if key is None or not (s["niche_key"] == key).any():
        key = s["niche_key"].iloc[0]
    st.session_state["solo_last"] = key
    detail(s[s["niche_key"] == key].iloc[0], w)


def detail(x, w):
    st.divider()
    h = st.columns([5, 1, 1], vertical_alignment="center")
    h[0].subheader(f"#{int(x['rank'])} · {x['niche']}")
    v3.watch_button(h[1], "niche", x["niche_key"], x["niche"], x, "solo")
    if h[2].button("Thẻ ý tưởng", icon=":material/lightbulb:", key=f"solo_idea_{x['niche_key']}",
                   width="stretch", help="Tạo brief MVP cho ngách này và lưu thành thẻ ý tưởng"):
        v3.save_idea(v3.make_brief(x), x)

    m = st.columns(5)
    m[0].metric("Điểm của bạn", f"{x['solo']:.0f}")
    m[1].metric("App mới kiếm/tháng", "–" if pd.isna(x["rev_new_med"]) else f"${x['rev_new_med']:,.0f}",
                help="Mức giữa, ước tính thô")
    m[2].metric("Cài/ngày app mới", data.fmt(x["new_per_day"]))
    m[3].metric("MVP", x["mvp"], f"độ khó {x['difficulty']:.1f}/5", delta_color="off")
    m[4].metric("App mới đang tăng", int(x["n_growing"]))

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("##### Điểm theo từng chỉ tiêu")
        parts = R.contributions(x, w)
        names = [p[1] for p in parts][::-1]
        fig = go.Figure()
        fig.add_bar(y=names, x=[p[2] * 100 for p in parts][::-1], orientation="h", name="Điểm chỉ tiêu (0–100)",
                    marker_color=["#e5484d" if p[3] > 0 else "#c9c9cf" for p in parts][::-1],
                    text=[f"{p[2] * 100:.0f} · nặng {p[3]:.0%}" for p in parts][::-1], textposition="auto",
                    hovertemplate="%{y}: %{x:.0f}/100<extra></extra>")
        fig.update_layout(height=340, margin=dict(l=0, r=0, t=0, b=0), xaxis_range=[0, 100], showlegend=False)
        st.plotly_chart(fig, width="stretch")
        st.caption("Thanh xám = chỉ tiêu bạn đặt trọng số 0. Chữ “nặng” = tỷ trọng của chỉ tiêu trong điểm.")
    with right:
        good, bad = R.reasons(x, w)
        st.markdown("##### ✅ Vì sao hợp")
        st.markdown("\n".join(f"- {t}" for t in good) or "- Không có điểm nổi bật.")
        st.markdown("##### ⚠️ Cần lưu ý")
        st.markdown("\n".join(f"- {t}" for t in bad) or "- Không thấy rủi ro lớn từ số liệu.")
        st.markdown("##### 💰 Cách kiếm tiền gợi ý")
        st.markdown(R.monetization_tip(x))

    a = data.apps()
    clone_box(a[a["app_id"].isin(x["app_ids"])], x["niche_key"])

    st.markdown("##### App mới trong ngách (≤ 1 năm), xếp theo doanh thu ước tính")
    a = a[a["app_id"].isin(x["app_ids"]) & a["new_1y"].fillna(False).astype(bool)]
    a = a.sort_values("rev_month", ascending=False)
    if a.empty:
        st.caption("Chưa có app mới.")
        return
    v3.master_detail(a, f"solo_apps_{x['niche_key']}",
                     ["icon", "title", "developer", "rev_month", "per_day", "installs", "age_days", "score",
                      "monetization", "indie"],
                     {"icon": st.column_config.ImageColumn("", width="small"),
                      "title": st.column_config.TextColumn("App", width="medium"),
                      "developer": "Nhà phát triển",
                      "rev_month": st.column_config.NumberColumn("$/tháng (thô)", format="dollar"),
                      "per_day": st.column_config.NumberColumn("Cài/ngày", format="localized"),
                      "installs": st.column_config.NumberColumn("Lượt cài", format="localized"),
                      "age_days": st.column_config.NumberColumn("Tuổi (ngày)", format="%d"),
                      "score": st.column_config.NumberColumn("★", format="%.1f"),
                      "monetization": "Kiếm tiền",
                      "indie": st.column_config.CheckboxColumn("Dev nhỏ")},
                     height=420)


def clone_box(apps, key):
    """3 app mẫu nên clone: app mới, đang có tiền, dev nhỏ, dễ làm, còn bị chê."""
    st.markdown("##### 🎯 Nên clone theo app nào")
    c = R.clone_candidates(apps).head(3)
    if c.empty:
        st.caption("Ngách chưa có app mới đủ số liệu để làm mẫu.")
        return
    st.caption("Chọn app mới (≤ 1 năm) đang kiếm được tiền, của dev nhỏ, dễ làm và còn bị chê. Đó là bằng chứng "
               "người đến sau làm được, và có chỗ để làm tốt hơn. Clone = học lõi tính năng và cách kiếm tiền, "
               "không chép tên, hình hay nội dung.")
    cols = st.columns(len(c), gap="medium")
    for col, (_, r) in zip(cols, c.iterrows()):
        with col.container(border=True):
            h = st.columns([1, 3], vertical_alignment="center")
            if r.get("icon"):
                h[0].image(r["icon"], width=56)
            h[1].markdown(f"**{r['title']}**  \n{r['developer']}")
            st.metric("Điểm làm mẫu", f"{r['clone_score']:.0f}", help="Thang 100: tiền 35%, tốc độ cài 20%, "
                      "dev nhỏ 15%, dễ làm 15%, còn bị chê 15%")
            st.caption(r["clone_why"])
            b = st.columns(2)
            b[0].link_button("Play", r["url"], icon=":material/open_in_new:", width="stretch")
            if b[1].button("Clone app này", key=f"clone_{key}_{r['app_id']}", type="primary", width="stretch",
                           help="Tạo thẻ ý tưởng từ app này. AI phân tích cách clone, cải tiến, UI/UX, kiếm tiền."):
                v3.save_idea(v3.make_brief(r), r)
