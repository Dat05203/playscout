"""Trang Bảng tin: Trending (tăng nhanh so với quy mô), Mới phát hành, Mới cập nhật — theo ngày, lọc thể loại."""
import pandas as pd
import plotly.express as px
import streamlit as st

import data
import ui
import v3

MODES = {
    "Trending": "Lượt cài mới mỗi ngày (đo giữa các lần quét) so với tổng lượt cài. App nhỏ mà tăng nhanh sẽ lên "
                "đầu, bắt được app sớm. App mới thấy lần đầu cần vài ngày mới có số đo.",
    "Tăng nhiều nhất": "Nhiều lượt cài mới mỗi ngày nhất (số tuyệt đối).",
    "Mới phát hành": "App vừa ra mắt, xếp theo ngày phát hành.",
    "Mới cập nhật": "App vừa ra bản mới trên Play, xếp theo ngày cập nhật.",
}
COLS = {
    "icon": st.column_config.ImageColumn("", width="small"),
    "title": st.column_config.TextColumn("App", width="medium"),
    "developer": st.column_config.TextColumn("Nhà phát triển"),
    "genre": st.column_config.TextColumn("Thể loại"),
    "trend": st.column_config.NumberColumn("Tăng/ngày", format="percent",
                                           help="Lượt cài mới mỗi ngày ÷ tổng lượt cài"),
    "per_day": st.column_config.NumberColumn("Cài/ngày", format="localized"),
    "installs": st.column_config.NumberColumn("Lượt cài", format="localized"),
    "score": st.column_config.NumberColumn("★", format="%.1f"),
    "ratings": st.column_config.NumberColumn("Đánh giá", format="localized"),
    "released": st.column_config.DateColumn("Ra mắt", format="YYYY-MM-DD"),
    "updated_day": st.column_config.DateColumn("Cập nhật", format="YYYY-MM-DD"),
    "version": st.column_config.TextColumn("Bản"),
    "indie": st.column_config.CheckboxColumn("Dev nhỏ"),
}


def page():
    ui.title("Bảng tin", "App đang lên, app vừa ra mắt và app vừa cập nhật trong dữ liệu PlayScout, "
                         "lọc theo thể loại. Bấm tên app để xem phân tích bên phải.")
    df = data.apps().merge(data.app_updates(), on="app_id", how="left")
    last = df["last_day"].max()

    mode = ui.seg("Xem", list(MODES), "feed_mode", help="\n\n".join(f"**{k}**: {v}" for k, v in MODES.items()))
    st.caption(MODES[mode])
    c = st.columns([2, 3, 2, 2, 2])
    with c[0]:
        kind = ui.seg("Loại", ["Tất cả", "App", "Game"], "feed_kind")
    pool = df if kind == "Tất cả" else df[df["type"] == kind]
    genres = ["Tất cả"] + sorted(pool["genre"].dropna().unique())
    genre = c[1].selectbox("Thể loại", genres, key="feed_genre")
    days = c[2].selectbox("Trong", [1, 3, 7, 30, 90, 365], index=3, key="feed_days",
                          format_func=lambda d: "hôm nay" if d == 1 else f"{d} ngày",
                          help="Với Trending/Tăng nhiều nhất: chỉ tính app ra mắt trong khoảng này "
                               "(chọn 365 ngày để xem cả app cũ hơn).")
    min_inst = c[3].selectbox("Lượt cài tối thiểu", [0, 1_000, 10_000, 100_000], index=1, key="feed_min",
                              format_func=lambda n: f"{n:,}")
    with c[4]:
        st.write("")
        indie = st.toggle("Chỉ dev nhỏ", key="feed_indie")

    f = pool if genre == "Tất cả" else pool[pool["genre"] == genre]
    f = f[f["installs"].fillna(0) >= min_inst]
    if indie:
        f = f[f["indie"].fillna(False).astype(bool)]
    since = last - pd.Timedelta(days=days - 1)
    f = f.copy()
    f["trend"] = f["v7"] / f["installs"].where(f["installs"] > 0)  # chỉ dùng mức tăng đo thật giữa các lần quét

    if mode in ("Trending", "Tăng nhiều nhất"):
        if days < 365:
            f = f[f["released"] >= since]
        f = f[(f["warn"] == "") & f["per_day"].notna()]
        if mode == "Trending":
            f = f[(f["installs"] >= max(min_inst, 1000)) & f["trend"].notna() & (f["trend"] > 0)]
        f = f.sort_values(["trend", "per_day"] if mode == "Trending" else ["per_day"], ascending=False)
        cols = ["icon", "title", "developer", "genre", "trend", "per_day", "installs", "score", "released", "indie"]
    else:
        col = "released" if mode == "Mới phát hành" else "updated_day"
        f = f[f[col] >= since].sort_values([col, "per_day"], ascending=False)
        cols = ["icon", "title", "developer", "genre", col, "installs", "per_day", "score", "version", "indie"]
        if len(f):
            cnt = f.groupby(f[col].dt.date).size().reset_index(name="Số app")
            cnt.columns = ["Ngày", "Số app"]
            if len(cnt) > 1:
                fig = px.bar(cnt, x="Ngày", y="Số app", height=180)
                fig.update_traces(marker_color="#e5484d")
                fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), xaxis_title=None)
                st.plotly_chart(fig, width="stretch")

    st.caption(f"{len(f):,} app · dữ liệu đến {last:%d/%m/%Y}. Chỉ gồm app PlayScout đã tìm thấy "
               "(qua từ khóa, app liên quan, top chart), không phải toàn bộ Google Play.")
    if f.empty:
        st.info("Không có app nào khớp bộ lọc. Thử nới khoảng thời gian hoặc lượt cài tối thiểu.")
        return
    v3.master_detail(f.head(500), f"feed_{mode}", cols, COLS, height=620)
