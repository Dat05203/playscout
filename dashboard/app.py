"""PlayScout dashboard.

Chạy:  .venv\\Scripts\\streamlit run dashboard\\app.py
"""
import json
import subprocess
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import data
import ui
import feed
import solo
import v3

st.set_page_config(page_title="PlayScout", page_icon=str(ui.ASSETS / "mark.svg"), layout="wide")
ui.setup()

PAGES = {}
ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- tiện ích chung

SCORE_BAR = dict(format="%d", min_value=0, max_value=100)
TABLE_COLS = {
    "icon": st.column_config.ImageColumn("", width="small"),
    "title": st.column_config.TextColumn("App", width="medium"),
    "type": st.column_config.TextColumn("Loại", width="small"),
    "genre": st.column_config.TextColumn("Thể loại"),
    "developer": st.column_config.TextColumn("Nhà phát triển"),
    "emerging": st.column_config.ProgressColumn("Mới nổi", **SCORE_BAR),
    "opportunity": st.column_config.ProgressColumn("Cơ hội", **SCORE_BAR),
    "age_days": st.column_config.NumberColumn("Tuổi (ngày)", format="%d"),
    "installs": st.column_config.NumberColumn("Lượt cài", format="localized"),
    "per_day": st.column_config.NumberColumn("Cài/ngày", format="localized"),
    "basis": st.column_config.TextColumn("Tính theo"),
    "ratings": st.column_config.NumberColumn("Đánh giá", format="compact"),
    "score": st.column_config.NumberColumn("★", format="%.2f"),
    "monetization": st.column_config.TextColumn("Kiếm tiền", width="small"),
    "rev_month": st.column_config.NumberColumn("$/tháng", format="dollar",
                                               help="Doanh thu ước tính thô từ lượt cài mới — chỉ để so sánh"),
    "mvp": st.column_config.TextColumn("MVP"),
    "released": st.column_config.DateColumn("Phát hành", format="DD/MM/YYYY"),
    "hit_countries": st.column_config.TextColumn("Top tìm kiếm ở", help="Quốc gia app nằm trong top kết quả tìm kiếm"),
    "launch": st.column_config.TextColumn("Phát hành ở"),
    "live_countries": st.column_config.TextColumn("Đã có ở", help="Quốc gia app đã phát hành (trong 12 thị trường kiểm tra)"),
    "n_live": st.column_config.NumberColumn("Số nước", format="%d/12"),
    "ocean": st.column_config.TextColumn("Đại dương", width="small",
                                         help="Xanh: ≤ 6 đối thủ và ≤ 1 đối thủ mạnh · Đỏ: ≥ 20 đối thủ hoặc ≥ 5 đối thủ mạnh"),
    "comp_n": st.column_config.NumberColumn("Đối thủ", format="%d",
                                            help="App tương tự ≥ 10k cài (cùng ngách + Google Play gợi ý), khác nhà phát triển"),
    "comp_big": st.column_config.NumberColumn("Đối thủ mạnh", format="%d", help="Đối thủ ≥ 1 triệu cài"),
    "comp_leader": st.column_config.TextColumn("Đối thủ lớn nhất"),
    "indie": st.column_config.CheckboxColumn("Indie", width="small"),
    "warn": st.column_config.TextColumn("Cảnh báo"),
    "rank": st.column_config.NumberColumn("Hạng", format="%d"),
    "confidence": st.column_config.TextColumn("Tin cậy", width="small",
                                              help="Cao / Trung bình / Thấp theo số ngày dữ liệu, số review, số đối thủ đã biết"),
    "action": st.column_config.TextColumn("Nên", help="≥ 80 nghiên cứu ngay · 65–79 xem thêm · < 65 để sau"),
    "feas_flags": st.column_config.TextColumn("Vừa sức 1 người"),
    "r7": st.column_config.NumberColumn("Đánh giá mới/ngày", format="localized"),
    "best_rank": st.column_config.NumberColumn("Hạng chart", format="%d", help="Hạng tốt nhất hôm nay trong top chart Google Play"),
    "rank_up": st.column_config.NumberColumn("Lên hạng", format="%+d", help="Số bậc tăng so với lần thu chart trước"),
    "url": st.column_config.LinkColumn("Play", display_text="mở", width="small"),
}
DEFAULT_COLS = ["icon", "title", "developer", "genre", "released", "opportunity", "confidence", "emerging", "ocean", "comp_n", "comp_big",
                "installs", "per_day", "age_days", "score", "monetization", "rev_month", "mvp", "comp_leader",
                "warn", "url"]


def app_table(df, key, cols=DEFAULT_COLS, height=None):
    """Bảng app; bấm chọn 1 dòng để mở trang chi tiết."""
    show = df[[c for c in cols if c in df.columns] + ["app_id"]].reset_index(drop=True)
    ev = st.dataframe(show, key=key, hide_index=True, width="stretch", height=height or "auto",
                      column_config={**TABLE_COLS, "app_id": None},
                      on_select="rerun", selection_mode="single-cell")
    r = v3.picked_row(ev)
    if r is not None:
        open_app(show.loc[r, "app_id"])


def open_app(app_id):
    st.session_state["app_id"] = app_id
    st.switch_page(PAGES["detail"])


PAGE_SUB = {
    "Tổng quan": "Nghiên cứu thị trường app/game Android · dữ liệu công khai, chạy trên máy bạn",
    "App mới nổi": "App ra mắt gần đây đang tăng nhanh · chấm điểm Cơ hội mỗi sáng",
    "Soft launch": "App/game mới chỉ phát hành ở vài nước để thử số liệu trước khi ra toàn cầu",
}


def header():
    t = st.session_state.get("_page_title", "PlayScout")
    ui.title(t, PAGE_SUB.get(t))


def data_days():
    return int(data.q("SELECT COUNT(DISTINCT day) n FROM snapshots")["n"][0])


def few_days_note():
    if data_days() < 3:
        st.warning("Mới có dưới 3 ngày dữ liệu: 'Cài/ngày' đang là **trung bình từ ngày ra mắt**. "
                   "Sau vài ngày tool chạy tự động, sẽ đo được tốc độ tăng và gia tốc thật.")


def clean_new(df):
    return df[df["new_1y"] & (df["warn"] == "") & df["emerging"].notna()]


# ---------------------------------------------------------------- 1. Tổng quan

def page_overview():
    header()
    df = data.apps()
    cnt = data.counts()
    r = data.runs()
    c = st.columns(5)
    c[0].metric("App đã phân tích", f"{len(df):,}")
    c[1].metric("Phát hiện hôm nay", f"{(pd.to_datetime(df['first_seen']) == df['last_day'].max()).sum():,}")
    c[2].metric("Từ khóa", f"{int(cnt['kws']) + int(cnt['sugs']):,}", help="Từ khóa đã tìm + gợi ý tìm kiếm đã thu")
    c[3].metric("Số ngày dữ liệu", int(cnt["days"]), help="Cần ≥ 3 ngày để đo tốc độ tăng 7 ngày")
    c[4].metric("Lần chạy cuối", pd.to_datetime(r.iloc[0]["finished"]).strftime("%d/%m %H:%M") if len(r) else "–")
    few_days_note()

    left, right = st.columns(2)
    with left:
        st.subheader("🚀 Top 10 mới nổi (indie, ≤ 1 năm)")
        top = clean_new(df[df["indie"]]).nlargest(10, "emerging")
        for _, a in top.iterrows():
            if st.button(f"**{a['emerging']:.0f}** · {a['title']} — {a['installs']:,.0f} cài, "
                         f"~{a['per_day']:,.0f}/ngày, {a['age_days']:.0f} ngày · {a['mvp']}",
                         key=f"ov_{a['app_id']}", type="tertiary"):
                open_app(a["app_id"])
    with right:
        st.subheader("🧩 Top 10 ngách")
        n = data.niche_table()
        for i, x in n.head(10).iterrows():
            if st.button(f"**{x['score']:.0f}** · {x['niche']} ({x['n_apps']} app, {x['n_growing']} app mới đang tăng)",
                         key=f"ovn_{i}", type="tertiary"):
                st.session_state["niche_key"] = x["niche_key"]
                st.switch_page(PAGES["niches"])

    st.subheader("🔔 Cảnh báo gần đây")
    w = df[(df["warn"] != "") & df["new_1y"]].sort_values("first_seen", ascending=False).head(15)
    st.caption("App có lượt cài bất thường — có thể đăng lại app cũ hoặc chạy quảng cáo mua lượt cài (UA). "
               "Không nên coi đây là nhu cầu tự nhiên.")
    app_table(w, "ov_warn", ["icon", "title", "developer", "installs", "ratings", "age_days", "warn", "url"])

    st.subheader("🔥 Thể loại đang nóng (app ≤ 1 năm, bỏ app có cảnh báo)")
    cn = clean_new(df)
    g = (cn.groupby(["type", "genre"]).agg(so_app=("app_id", "count"), cai_ngay=("per_day", "sum"))
         .reset_index().nlargest(20, "cai_ngay"))
    fig = px.bar(g.sort_values("cai_ngay"), x="cai_ngay", y="genre", color="type", orientation="h",
                 hover_data=["so_app"], height=520,
                 labels={"cai_ngay": "Tổng lượt cài/ngày của app mới", "genre": "", "type": ""})
    st.plotly_chart(fig, width="stretch")


# ---------------------------------------------------------------- lọc thời gian / quốc gia

import config  # noqa: E402
import softlaunch  # noqa: E402

COUNTRY_OPTS = [c for c, _ in config.COUNTRIES]


def country_name(code):
    return f"{code.upper()} · {softlaunch.COUNTRY_NAMES.get(code, code)}"


TIME_PRESETS = {"7 ngày": 7, "30 ngày": 30, "90 ngày": 90, "180 ngày": 180, "365 ngày": 365,
                "Tùy chọn": None}


def time_filter(col, key, default="365 ngày"):
    """Chọn khoảng ngày phát hành. Trả về (từ, đến) dạng Timestamp."""
    today = pd.Timestamp.today().normalize()
    with col:
        pick = ui.seg("Phát hành trong", TIME_PRESETS, f"{key}_tp", default=default)
    if TIME_PRESETS[pick]:
        return today - pd.Timedelta(days=TIME_PRESETS[pick]), today + pd.Timedelta(days=1)
    d = col.date_input("Từ ngày – đến ngày", (today - pd.Timedelta(days=90), today), key=f"{key}_dr",
                       format="DD/MM/YYYY")
    if isinstance(d, (list, tuple)) and len(d) == 2:
        return pd.Timestamp(d[0]), pd.Timestamp(d[1]) + pd.Timedelta(days=1)
    return pd.Timestamp(d[0] if isinstance(d, (list, tuple)) else d), today + pd.Timedelta(days=1)


# ---------------------------------------------------------------- 2. App mới nổi

SORTS = {"Điểm mới nổi": "emerging", "Điểm cơ hội": "opportunity", "Cài/ngày": "per_day",
         "Doanh thu thô": "rev_month"}


def page_emerging():
    header()
    df = data.apps()
    k = st.columns(4)
    k[0].metric("Nghiên cứu ngay", int((df["action"] == "Nghiên cứu ngay").sum()), help="Điểm Cơ hội ≥ 80 và đủ dữ liệu")
    k[1].metric("Xem thêm", int((df["action"] == "Xem thêm").sum()), help="Điểm Cơ hội 65–79")
    k[2].metric("Mới vào top chart hôm nay", int(df["new_in_chart"].sum()) if "new_in_chart" in df else 0)
    try:
        gap = int(data.q("SELECT COUNT(*) n FROM ios_android WHERE android_id IS NULL")["n"][0])
    except Exception:
        gap = 0
    k[3].metric("Hit iPhone chưa có Android", gap, help="Xem ở trang Top chart")

    with st.container(border=True):
        chip = v3.chip_pick("em_chip")
        c = st.columns([1.1, 2.6, 2.6], gap="medium")
        with c[0]:
            kind = ui.seg("Loại", ["Tất cả", "App", "Game"], "em_kind")
        rng = time_filter(c[1], "em")
        with c[2]:
            sort = ui.seg("Sắp xếp", SORTS, "em_sort", default="Điểm cơ hội")
        c2 = st.columns([2.2, 2.6, 1.5], gap="medium", vertical_alignment="bottom")
        with c2[0]:
            countries = ui.multi("Top tìm kiếm ở", COUNTRY_OPTS, "em_cc", fmt=str.upper,
                                 help="App đứng trong top tìm kiếm Google Play ở quốc gia này. "
                                      "Lượt cài là số toàn cầu (Google Play không công bố theo nước).")
        with c2[1]:
            oceans = ui.multi("Đại dương", ["🟢 Xanh", "🟡 Vừa", "🔴 Đỏ", "⚪ Chưa rõ"], "em_ocean")
        with c2[2].popover("Thêm bộ lọc", icon=":material/tune:", width="stretch"):
            text = st.text_input("Tìm theo tên / nhà phát triển", key="em_text")
            min_pd = st.number_input("Cài/ngày tối thiểu", 0, 1_000_000, 200, step=100, key="em_minpd")
            genres = st.multiselect("Thể loại", sorted(df["genre"].dropna().unique()), key="em_genre")
            indie = st.toggle("Chỉ indie", True, key="em_indie",
                              help="Bỏ app của studio lớn (tên lớn, ≥ 25 app hoặc ≥ 100M tổng cài)")
            mvp = st.toggle("Vừa sức MVP (≤ 6 tuần)", False, key="em_mvp")
            hide = st.toggle("Ẩn app nghi chạy UA / đăng lại", True, key="em_hide")

    f = df[df["emerging"].notna() & df["released"].between(*rng) & (df["per_day"] >= min_pd)]
    if countries:
        f = f[f["hit_countries"].map(lambda s: any(x in s.split(",") for x in countries))]
    if kind != "Tất cả":
        f = f[f["type"] == kind]
    if indie:
        f = f[f["indie"]]
    if mvp:
        f = f[f["mvp_weeks"] <= 6]
    if hide:
        f = f[f["warn"] == ""]
    if oceans:
        f = f[f["ocean"].isin(oceans)]
    if genres:
        f = f[f["genre"].isin(genres)]
    if text:
        f = f[f["title"].str.contains(text, case=False, na=False)
              | f["developer"].str.contains(text, case=False, na=False)]
    f = v3.apply_chip(f, chip)
    f = f.sort_values(SORTS[sort], ascending=False)
    vc = f["ocean"].value_counts()
    st.caption(f"{len(f):,} app · " + " · ".join(f"{o}: {vc.get(o, 0)}" for o in ["🟢 Xanh", "🟡 Vừa", "🔴 Đỏ", "⚪ Chưa rõ"])
               + " · bấm vào tên app để xem phân tích bên phải")
    v3.master_detail(f.head(500), "em_table", ["icon", "title", "opportunity", "confidence", "emerging", "ocean",
                                                "per_day", "installs", "released", "score", "best_rank", "rank_up",
                                                "genre", "developer",
                                                "comp_n", "mvp", "monetization", "warn"], TABLE_COLS, height=720)
    gap = f.head(100)
    gap = gap[gap["comp_missing"] >= 1]
    if len(gap):
        st.caption(f"{len(gap)} app trong 100 dòng đầu còn {int(gap['comp_missing'].sum())} app tương tự chưa có dữ liệu "
                   "(nhãn có thể chưa chính xác). Lượt chạy hằng ngày sẽ tự lấy dần.")
        if st.button("Lấy ngay dữ liệu đối thủ còn thiếu cho 100 dòng đầu"):
            fetch_missing_competitors(gap["app_id"].tolist())
    with st.expander("Các điểm số được tính thế nào?"):
        st.markdown(
            "- **Mới nổi (0–100):** 55% tốc độ cài/ngày (so với các app ≤ 1 năm khác), 15% độ trẻ, "
            "15% điểm sao, 15% gia tốc (khi đã có ≥ 2 tuần dữ liệu). App có cảnh báo bị trừ 40%.\n"
            "- **Cơ hội (0–100)** — công thức Master Plan bản cho app: 20% nhu cầu, 15% tăng trưởng, "
            "15% khoảng trống cạnh tranh, 15% kiếm tiền, **25% vừa sức 1 người** (độ khó + chạy offline được không, "
            "cần server/API AI không, dùng hằng ngày không), 10% điểm đau (vấn đề lặp lại trong review 1–3★ ở ≥ 2 app). "
            "Phần nào **thiếu dữ liệu thì để trống, không tính là 0**; điểm tính trên các phần đã có và ghi **độ phủ**. "
            "Độ phủ < 70% hoặc thiếu Nhu cầu / Vừa sức → độ tin cậy Thấp, nhãn \"Thiếu dữ liệu\". "
            "Tăng trưởng gồm: tốc độ cài 7 ngày, gia tốc, đánh giá mới/ngày, số bậc lên hạng trong top chart. "
            "Trọng số chỉnh được ở trang **Cài đặt & nguồn**. "
            "Ngưỡng: ≥ 80 nghiên cứu ngay · 65–79 xem thêm · < 65 để sau. Bấm 1 app → tab **Điểm số** để xem từng phần.\n"
            "- **Đối thủ:** app tương tự có ≥ 10k cài, khác nhà phát triển = app cùng ngách (thể loại + từ khóa chung "
            "trong tên) cộng với app Google Play hiển thị là \"tương tự\". **Đối thủ mạnh** = ≥ 1 triệu cài.\n"
            "- **Đại dương:** 🟢 Xanh ≤ 6 đối thủ và ≤ 1 đối thủ mạnh · 🔴 Đỏ ≥ 20 đối thủ hoặc ≥ 5 đối thủ mạnh · "
            "🟡 Vừa ở giữa · ⚪ Chưa rõ khi biết < 3 đối thủ mà còn ≥ 3 app tương tự chưa lấy dữ liệu.\n"
            "- **MVP:** thời gian 1 người làm bản đầu, suy từ thể loại và từ khóa (AI, online, 3D… khó hơn).\n"
            "- **$/tháng:** ước tính rất thô = cài/ngày × 30 × giá trị mỗi lượt cài theo mô hình kiếm tiền "
            "(ads 0,03$, iap 0,15$, iap+ads 0,12$). Chỉ dùng để so sánh tương đối.")
    st.download_button("Tải CSV", f.drop(columns=["summary", "histogram"], errors="ignore")
                       .to_csv(index=False).encode("utf-8-sig"), "playscout_moinoi.csv", "text/csv")


def fetch_missing_competitors(app_ids):
    """Lấy chi tiết các app tương tự còn thiếu trong dữ liệu để đếm đối thủ cho chính xác."""
    from concurrent.futures import ThreadPoolExecutor
    import collect
    import db
    rel = data.related_many(app_ids)
    known = set(data.apps()["app_id"])
    todo = sorted(set(rel["related_id"]) - known)
    con = data.write_con()
    done = 0
    bar = st.progress(0.0, text=f"Đang lấy {len(todo)} app đối thủ…")

    def get(a):
        try:
            return a, collect.fetch_detail(a)
        except Exception:
            return a, None
    with ThreadPoolExecutor(4) as ex:
        for i, (a, r) in enumerate(ex.map(get, todo), 1):
            if r:
                d, links = r
                rel_d = collect.parse_released(d.get("released"))
                db.upsert_app(con, d, rel_d.isoformat() if rel_d else None, "competitor", 9)
                db.insert_snapshot(con, d)
                db.add_related(con, a, links, "related")
                done += 1
            bar.progress(i / max(len(todo), 1), text=f"{i}/{len(todo)} app")
    con.commit()
    con.close()
    st.cache_data.clear()
    st.toast(f"Đã lấy {done} app đối thủ")
    st.rerun()


# ---------------------------------------------------------------- Top soft launch

LAUNCH_SORTS = {"Lượt cài": "installs", "Cài/ngày": "per_day", "Mới phát hành": "released", "Số nước": "n_live"}


def page_softlaunch():
    header()
    df = data.apps()
    checked = df[df["avail_checked"].notna()]
    sl = df[df["launch"].isin(["Soft launch", "Đăng ký trước"])]
    m = st.columns(4)
    m[0].metric("Đang soft launch", int((sl["launch"] == "Soft launch").sum()))
    m[1].metric("Đăng ký trước", int((sl["launch"] == "Đăng ký trước").sum()))
    m[2].metric("App đã kiểm tra quốc gia", f"{len(checked):,}")
    m[3].metric("Chưa phát hành ở Mỹ (chờ kiểm tra)",
                int((df["us_status"].isin(["no", "pre"]) & df["avail_checked"].isna()).sum()))
    st.caption("Soft launch = app/game mới chỉ phát hành ở vài quốc gia (chưa có ở Mỹ) để thử số liệu trước khi ra toàn cầu. "
               "Tool kiểm tra 12 thị trường: " + ", ".join(country_name(x) for x in softlaunch.PANEL) + ". "
               "Mỗi ngày kiểm tra tối đa 300 app, kiểm tra lại sau 7 ngày.")

    with st.container(border=True):
        c = st.columns([1.1, 3, 2.6])
        with c[0]:
            kind = ui.seg("Loại", ["Game", "App", "Tất cả"], "sl_kind")
        with c[1]:
            states = ui.multi("Trạng thái", ["Soft launch", "Đăng ký trước", "Bản khu vực", "Giới hạn khu vực"], "sl_states",
                              default=["Soft launch", "Đăng ký trước"])
        rng = time_filter(c[2], "sl", default="365 ngày")
        c = st.columns([4, 2.2, 1.6])
        with c[0]:
            where = ui.multi("Đang phát hành ở", softlaunch.PANEL, "sl_where", fmt=str.upper)
        with c[1]:
            sort = ui.seg("Sắp xếp", LAUNCH_SORTS, "sl_sort")
        with c[2]:
            text = st.text_input("Tìm theo tên / nhà phát triển", key="sl_text")

    f = df[df["launch"].isin(states)]
    if kind != "Tất cả":
        f = f[f["type"] == kind]
    day = f["released"].fillna(pd.to_datetime(f["first_seen"]))
    f = f[day.between(*rng)]
    if where:
        f = f[f["live_countries"].map(lambda s: all(x.upper() in s.split(", ") for x in where))]
    if text:
        f = f[f["title"].str.contains(text, case=False, na=False)
              | f["developer"].str.contains(text, case=False, na=False)]
    f = f.sort_values(LAUNCH_SORTS[sort], ascending=False, na_position="last")
    st.caption(f"{len(f):,} app · bấm vào một dòng để xem chi tiết. Lượt cài là số toàn cầu tại các nước đã phát hành.")
    v3.master_detail(f.head(500), "sl_table", ["icon", "title", "developer", "genre", "released", "launch",
                                               "live_countries", "n_live", "installs", "per_day", "score",
                                               "monetization", "comp_n"], TABLE_COLS, height=620)

    if len(f):
        st.subheader("Thị trường hay được chọn để soft launch")
        cnt = (f["live_countries"].str.split(", ").explode().loc[lambda s: s != ""]
               .value_counts().rename_axis("nước").reset_index(name="số app"))
        cnt["nước"] = cnt["nước"].map(lambda x: country_name(x.lower()))
        st.plotly_chart(px.bar(cnt, x="nước", y="số app", height=320, labels={"nước": ""})
                        .update_traces(marker_color="#e5484d"), width="stretch")
    if checked.empty:
        st.info("Chưa có app nào được kiểm tra quốc gia. Lần kiểm tra đầu đang chạy hoặc sẽ chạy trong lượt hằng ngày.")


# ---------------------------------------------------------------- 3. Chi tiết app

def page_detail():
    df = data.apps()
    ui.title("Chi tiết app")
    options = df.sort_values("installs", ascending=False)
    labels = dict(zip(options["app_id"], options["title"] + "  ·  " + options["developer"].fillna("")))
    cur = st.session_state.get("app_id") or clean_new(df).nlargest(1, "emerging")["app_id"].iloc[0]
    ids = list(labels)
    app_id = st.selectbox("Chọn app", ids, index=ids.index(cur) if cur in ids else 0,
                          format_func=lambda i: labels[i])
    st.session_state["app_id"] = app_id
    a = df[df["app_id"] == app_id].iloc[0]

    h = st.columns([1, 8])
    if a["icon"]:
        h[0].image(a["icon"], width=96)
    with h[1]:
        st.subheader(a["title"])
        st.markdown(f"**{a['developer']}** ({'indie' if a['indie'] else 'studio lớn'}) · {a['genre']} · {a['type']} · "
                    + (f"ra mắt {a['released']:%d/%m/%Y} ({int(a['age_days'])} ngày)" if pd.notna(a["released"])
                       else "không rõ ngày ra mắt"))
        st.markdown(f"[Mở trên Google Play]({a['url']})  ·  Kiếm tiền: {a['monetization']}  ·  "
                    f"MVP: {a['mvp']} (độ khó {a['difficulty']:.1f}/5)"
                    + (f"  ·  ⚠️ {a['warn']}" if a["warn"] else ""))
        if a["summary"]:
            st.caption(a["summary"])
        wb = st.columns([1, 1, 4])
        v3.watch_button(wb[0], "app", a["app_id"], a["title"], a, "detail")

    c = st.columns(7)
    c[0].metric("Mới nổi", f"{a['emerging']:.0f}" if pd.notna(a["emerging"]) else "–")
    c[1].metric("Cơ hội", f"{a['opportunity']:.0f}" if pd.notna(a["opportunity"]) else "–")
    c[2].metric("Lượt cài", data.fmt(a["installs"]))
    c[3].metric("Cài/ngày", data.fmt(a["per_day"]), help=f"Tính {a['basis']}")
    c[4].metric("Đánh giá", data.fmt(a["ratings"]),
                help="Tỷ lệ đánh giá/lượt cài: " + (f"{a['rating_ratio']:.4%}" if pd.notna(a["rating_ratio"]) else "–"))
    c[5].metric("Điểm sao", f"{a['score']:.2f}" if pd.notna(a["score"]) else "–")
    c[6].metric("$/tháng (thô)", f"${a['rev_month']:,.0f}" if pd.notna(a["rev_month"]) else "–")
    if a["launch"]:
        st.markdown(f"**Phát hành:** {a['launch']}" + (f" · đã có ở {a['live_countries']} ({int(a['n_live'])}/12 nước kiểm tra)"
                                                         if a["live_countries"] else ""))
    st.markdown(f"**Cạnh tranh:** {a['ocean']} · {int(a['comp_n'])} đối thủ (≥ 10k cài), {int(a['comp_big'])} đối thủ ≥ 1M cài"
                + (f" · lớn nhất: {a['comp_leader']}" if a["comp_leader"] else ""))

    hist = data.history(app_id)
    left, right = st.columns([2, 1])
    with left:
        st.markdown("**Lượt cài và đánh giá theo ngày**")
        if len(hist) < 2:
            st.info("Mới có 1 ngày dữ liệu. Biểu đồ sẽ có đường khi tool chạy thêm các ngày sau.")
        m = hist.melt("day", ["installs", "ratings"], var_name="chỉ số", value_name="giá trị")
        m["chỉ số"] = m["chỉ số"].map({"installs": "Lượt cài", "ratings": "Đánh giá"})
        fig = px.line(m, x="day", y="giá trị", facet_row="chỉ số", markers=True, height=420,
                      labels={"day": "", "giá trị": ""})
        fig.update_yaxes(matches=None)
        st.plotly_chart(fig, width="stretch")
    with right:
        st.markdown("**Phân bố sao (mới nhất)**")
        try:
            hs = json.loads(hist["histogram"].iloc[-1]) or []
        except (TypeError, ValueError):
            hs = []
        if hs:
            tot = sum(x or 0 for x in hs) or 1
            hd = pd.DataFrame({"sao": ["1★", "2★", "3★", "4★", "5★"], "số": hs})
            hd["%"] = hd["số"] / tot
            fig = px.bar(hd, x="%", y="sao", orientation="h", text=hd["%"].map("{:.0%}".format),
                         height=300, labels={"sao": "", "%": ""}, color="sao",
                         color_discrete_sequence=["#e5484d", "#e8833a", "#e8c13a", "#8cc152", "#3aa757"])
            fig.update_layout(showlegend=False, xaxis_tickformat=".0%")
            st.plotly_chart(fig, width="stretch")
            st.caption(f"1–2 sao: {(hd['số'][:2].sum() / tot):.0%} tổng đánh giá")
        else:
            st.caption("Chưa có phân bố sao.")

    t0, ts, tb, t1, t2, t3 = st.tabs(["Điểm đau (review 1–3★)", "Điểm Cơ hội", "Brief & prompt", "App liên quan",
                                      "Từ khóa tìm ra app", "Mô tả"])
    with t0:
        rv = data.reviews()
        rv = rv[rv["app_id"] == app_id]
        if rv.empty:
            st.caption("Chưa đọc review của app này.")
        else:
            v3.pain_bars(rv)
        cc = st.columns([1, 1, 3])
        if cc[0].button("Đọc review 1–3★ (+5★)", key="get_rv"):
            v3.mine_reviews(app_id, a["title"])
        if cc[1].button("Mở trong Review Miner", key="to_miner"):
            st.session_state["miner_app"] = app_id
            st.switch_page(PAGES["miner"])
    with ts:
        v3.score_explain(a)
    with tb:
        v3.studio(a, "detail_studio")
    with t1:
        rel = data.related(app_id)
        r = df[df["app_id"].isin(rel["app_id"])].sort_values("per_day", ascending=False)
        st.caption(f"{len(r)} app liên quan đã có trong dữ liệu (app tương tự + cùng nhà phát triển)")
        app_table(r, "rel_table", ["icon", "title", "developer", "age_days", "installs", "per_day",
                                   "emerging", "warn"])
    with t2:
        kh = data.keyword_hits(app_id)
        if len(kh):
            st.dataframe(kh[["keyword", "country", "rank", "day"]], hide_index=True,
                         column_config={"keyword": "Từ khóa", "country": "Quốc gia", "rank": "Hạng", "day": "Ngày"})
        else:
            st.caption("App này được tìm ra qua mở rộng, không đứng trong kết quả tìm kiếm nào.")
    with t3:
        st.text(data.description(app_id) or "")


def fetch_reviews(app_ids, per_app=100):
    """Thu review 1–2★ trực tiếp từ Play rồi lưu vào bảng tín hiệu."""
    import db
    from sources import playreviews
    titles = data.apps().set_index("app_id")["title"]
    con = data.write_con()
    n = 0
    with st.spinner(f"Đang đọc review của {len(app_ids)} app…"):
        for a in app_ids:
            try:
                items = playreviews.fetch_sample(a, per_app // 3, 0)
                n += db.add_signals(con, playreviews.to_rows(a, titles.get(a, a), items))
            except Exception as e:
                st.warning(f"{a}: {e}")
    con.close()
    data.reviews.clear()
    st.toast(f"Đã thu {n} review mới")
    st.rerun()


def pain_view(rv):
    import niches
    p = niches.pains(rv)
    st.caption(f"{len(rv)} review 1–2★")
    if p.empty:
        st.caption("Không phân loại được review nào.")
    for _, x in p.iterrows():
        st.markdown(f"{x['pain']} — **{x['share']:.0%}**")
        st.progress(float(x["share"]))
        with st.expander("Ví dụ"):
            for e in x["examples"]:
                st.markdown(f"> {e}")
    return p


# ---------------------------------------------------------------- 4. Ngách & đề xuất

def page_niches():
    import niches
    header()
    df = data.apps()
    n = data.niche_table()
    c = st.columns(4)
    with c[0]:
        kind = ui.seg("Loại", ["Tất cả", "App", "Game"], "ni_kind")
    max_diff = c[1].slider("Độ khó tối đa", 1.0, 5.0, 3.3, 0.1)
    min_apps = c[2].number_input("Số app tối thiểu", 4, 500, 4)
    text = c[3].text_input("Tìm ngách", placeholder="vd: astrology, sort, wallpaper")
    f = n[(n["difficulty"] <= max_diff) & (n["n_apps"] >= min_apps)]
    if kind != "Tất cả":
        f = f[f["type"] == kind]
    if text:
        f = f[f["niche"].str.contains(text, case=False)]
    f = f.reset_index(drop=True)
    ev = st.dataframe(
        f[["niche", "score", "n_apps", "n_growing", "new_per_day", "rev_month", "top3_share", "big_share",
           "difficulty", "mvp", "has_idea"]],
        hide_index=True, width="stretch", height=460, key="niche_table",
        on_select="rerun", selection_mode="single-cell",
        column_config={
            "niche": st.column_config.TextColumn("Ngách", width="large"),
            "score": st.column_config.ProgressColumn("Điểm", **SCORE_BAR),
            "n_apps": "Số app", "n_growing": "App mới đang tăng",
            "new_per_day": st.column_config.NumberColumn("Cài/ngày (app mới)", format="localized"),
            "rev_month": st.column_config.NumberColumn("$/tháng (thô)", format="dollar"),
            "top3_share": st.column_config.NumberColumn("Top3 chiếm", format="percent"),
            "big_share": st.column_config.NumberColumn("Studio lớn", format="percent"),
            "difficulty": st.column_config.NumberColumn("Độ khó", format="%.1f"),
            "mvp": "MVP", "has_idea": st.column_config.CheckboxColumn("Có đề xuất"),
        })
    st.caption(f"{len(f)} ngách · bấm vào một ngách để xem đối thủ, điểm đau và đề xuất ý tưởng. "
               "Ngách = thể loại + từ khóa chung trong tên app.")
    rows = [r] if (r := v3.picked_row(ev)) is not None else []
    key = f.loc[rows[0], "niche_key"] if rows else st.session_state.get("niche_key")
    if key is None or not (n["niche_key"] == key).any():
        return
    st.session_state["niche_key"] = key
    x = n[n["niche_key"] == key].iloc[0]
    apps = df[df["app_id"].isin(x["app_ids"])].sort_values("installs", ascending=False)

    st.divider()
    hh = st.columns([5, 1])
    hh[0].subheader(x["niche"])
    v3.watch_button(hh[1], "niche", key, x["niche"], x, "niche")
    st.caption("Từ khóa đặc trưng: " + x["keywords"])
    m = st.columns(6)
    m[0].metric("Điểm ngách", f"{x['score']:.0f}")
    m[1].metric("App mới đang tăng", int(x["n_growing"]))
    m[2].metric("Cài/ngày app mới", f"{x['new_per_day']:,.0f}")
    m[3].metric("Doanh thu thô", f"${x['rev_month']:,.0f}/th")
    m[4].metric("Top 3 chiếm", f"{x['top3_share']:.0%}")
    m[5].metric("Độ khó", f"{x['difficulty']:.1f}/5", x["mvp"], delta_color="off")

    comp = pd.DataFrame({"Thành phần": ["Nhu cầu (cài/ngày app mới)", "Đà (số app mới tăng)", "Dễ làm",
                                        "Cửa mở (top3 + studio lớn)", "Khoảng trống (1–2★)", "Tiền"],
                         "Giá trị": [x["s_demand"], x["s_momentum"], x["s_ease"], x["s_open"], x["s_gap"],
                                     x["s_money"]]})
    fig = px.bar(comp, x="Giá trị", y="Thành phần", orientation="h", height=260, range_x=[0, 1])
    fig.update_traces(marker_color="#e5484d")
    st.plotly_chart(fig, width="stretch")

    rv = data.reviews()
    rv = rv[rv["app_id"].isin(x["app_ids"])]
    left, right = st.columns([3, 2])
    with right:
        st.markdown("##### 😡 Điểm đau (review 1–3★ của top app)")
        p = pain_view(rv) if len(rv) else None
        if rv.empty:
            st.caption("Chưa có review của ngách này.")
        top5 = apps.head(5)["app_id"].tolist()
        if st.button("Đọc review 1–3★ của 5 app dẫn đầu", key="niche_rv"):
            fetch_reviews(top5, 80)
    with left:
        st.markdown("##### 💡 Đề xuất ý tưởng")
        st.markdown(niches.suggest(x, p, apps))
        st.caption("Đề xuất viết tự động từ số liệu. Muốn phân tích sâu hơn, dán hướng làm vào trang "
                   "**Nghiên cứu ý tưởng** (cần khóa Claude).")
        with st.expander("📝 Brief MVP đầy đủ & prompt vibe code"):
            v3.studio(x, "niche_studio", compact=True, apps=apps)
        with st.expander("📈 Xu hướng tìm kiếm (Google Trends)"):
            v3.trends_box([k for k in x["keywords"].split(", ")][:3], "niche")
    st.markdown("##### Đối thủ trong ngách")
    app_table(apps, "niche_apps", ["icon", "title", "developer", "installs", "per_day", "age_days", "score",
                                   "monetization", "indie", "emerging", "warn", "url"])


# ---------------------------------------------------------------- 5. Nhà phát triển

def page_devs():
    header()
    df = data.apps()
    st.caption("Studio nào đang ra nhiều app mới trúng (app ≤ 1 năm, bỏ app có cảnh báo).")
    y = clean_new(df)
    d = (y.groupby("developer")
         .agg(app_moi=("app_id", "count"), cai_ngay=("per_day", "sum"), tong_cai=("installs", "sum"),
              indie=("indie", "first"),
              app_tot_nhat=("title", lambda s: s.loc[y.loc[s.index, "per_day"].idxmax()]),
              the_loai=("genre", lambda s: ", ".join(s.value_counts().index[:3])))
         .reset_index().sort_values("cai_ngay", ascending=False))
    c = st.columns(2)
    min_apps = c[0].slider("Số app mới tối thiểu", 1, 10, 2)
    only_indie = c[1].checkbox("Chỉ indie", False)
    d = d[d["app_moi"] >= min_apps]
    if only_indie:
        d = d[d["indie"]]
    ev = st.dataframe(
        d, hide_index=True, width="stretch", height=500, on_select="rerun",
        selection_mode="single-cell", key="dev_table",
        column_config={"developer": "Nhà phát triển", "app_moi": "App mới",
                       "cai_ngay": st.column_config.NumberColumn("Cài/ngày", format="localized"),
                       "tong_cai": st.column_config.NumberColumn("Tổng cài app mới", format="compact"),
                       "indie": st.column_config.CheckboxColumn("Indie"),
                       "app_tot_nhat": "App tăng nhanh nhất", "the_loai": "Thể loại chính"})
    rows = [r] if (r := v3.picked_row(ev)) is not None else []
    if rows:
        dev = d.iloc[rows[0]]["developer"]
        st.subheader(f"Tất cả app của {dev}")
        app_table(df[df["developer"] == dev].sort_values("per_day", ascending=False), "dev_apps")


# ---------------------------------------------------------------- 6. Từ khóa

KW_COLS = {
    "keyword": "Từ khóa", "score": st.column_config.ProgressColumn("Điểm", **SCORE_BAR),
    "n_apps": "Số app", "n_growing": "App mới tăng",
    "new_per_day": st.column_config.NumberColumn("Cài/ngày mới", format="localized"),
    "top3_share": st.column_config.NumberColumn("Top3 %", format="percent"),
    "big_share": st.column_config.NumberColumn("Studio lớn", format="percent"),
    "difficulty": st.column_config.NumberColumn("Độ khó", format="%.1f"),
    "avg_score": st.column_config.NumberColumn("★ TB", format="%.2f"),
    "rev_month": st.column_config.NumberColumn("$/tháng", format="dollar"),
}


def page_keywords():
    import kwscore
    header()
    df = data.apps()
    with st.form("kw_quick"):
        st.markdown("**Phân tích nhanh một từ khóa** (tìm trên Google Play + lấy chi tiết 30 app, khoảng 15–30 giây)")
        c = st.columns([6, 1])
        kw = c[0].text_input("Từ khóa", placeholder="vd: screw puzzle, ai baby generator, idle mining",
                             label_visibility="collapsed")
        go = c[1].form_submit_button("Phân tích", type="primary", width="stretch")
    if go and kw.strip():
        con = data.write_con()
        with st.status(f"Đang phân tích '{kw}'…") as s:
            hits = kwscore.analyze(con, kw, progress=st.write)
            import analytics
            fresh = analytics.build_apps(con)
            con.close()
            s.update(label="Xong", state="complete")
        st.cache_data.clear()
        st.session_state["kw_result"] = (kw.strip().lower(), hits, fresh)
    if "kw_result" in st.session_state:
        k, hits, fresh = st.session_state["kw_result"]
        sc = kwscore.score(hits, fresh)
        top = hits.merge(fresh, on="app_id").sort_values("rank")
        st.markdown(f"#### Kết quả: *{k}*")
        if len(sc):
            r = sc.iloc[0]
            m = st.columns(6)
            m[0].metric("Điểm cơ hội", f"{r['score']:.0f}")
            m[1].metric("App mới đang tăng", int(r["n_growing"]))
            m[2].metric("Cài/ngày app mới", f"{r['new_per_day']:,.0f}")
            m[3].metric("Top 3 chiếm", f"{r['top3_share']:.0%}")
            m[4].metric("Studio lớn", f"{r['big_share']:.0%}")
            m[5].metric("Độ khó", f"{r['difficulty']:.1f}/5")
        app_table(top, "kw_quick_tbl", ["rank", "icon", "title", "developer", "installs", "per_day", "age_days",
                                        "score", "monetization", "indie", "emerging", "warn"])
        st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("🆕 Từ khóa mới xuất hiện (7 ngày)")
        st.caption("Gợi ý tìm kiếm Google Play thấy lần đầu — thường là dấu hiệu sớm của trend")
        sg = data.suggestions(7)
        if sg.empty:
            st.info("Chưa có gợi ý tìm kiếm. Lượt chạy hằng ngày sẽ tự thu.")
        else:
            kt = data.keyword_table()
            sg = sg.merge(kt[["keyword", "score"]], on="keyword", how="left") if len(kt) else sg.assign(score=None)
            first_day = sg["first_seen"].min()
            if (sg["first_seen"] == first_day).all():
                st.caption("Đây là lần thu đầu tiên nên mọi gợi ý đều 'mới'. Từ ngày mai chỉ hiện gợi ý thật sự mới.")
            st.dataframe(sg[["keyword", "seed", "first_seen", "score"]], hide_index=True, width="stretch", height=480,
                         column_config={"keyword": "Từ khóa", "seed": "Từ gốc", "first_seen": "Thấy lần đầu",
                                        "score": st.column_config.NumberColumn("Điểm", format="%d")})
    with right:
        st.subheader("🎯 Từ khóa cơ hội")
        st.caption("Nhu cầu từ app mới cao + top không bị chiếm chặt + dễ làm")
        kt = data.keyword_table()
        st.dataframe(kt[list(KW_COLS)], hide_index=True, width="stretch", height=480, column_config=KW_COLS)

    st.subheader("Ai đang đứng top một từ khóa")
    kh = data.keyword_hits()
    c = st.columns(2)
    kw2 = c[0].selectbox("Từ khóa", sorted(kh["keyword"].unique()))
    countries = sorted(kh.loc[kh["keyword"] == kw2, "country"].unique())
    country = c[1].segmented_control("Quốc gia", countries, default=countries[0] if countries else None)
    k = kh[(kh["keyword"] == kw2) & (kh["country"] == country)].merge(df, on="app_id").sort_values("rank")
    app_table(k, "kw_table", ["rank", "icon", "title", "developer", "age_days", "installs", "per_day",
                              "score", "monetization", "emerging", "warn"])


# ---------------------------------------------------------------- 7. Tra cứu

def page_lookup():
    header()
    store = ui.seg("Cửa hàng", ["Google Play", "App Store"], "lookup_store",
                   fmt=lambda x: {"Google Play": "Google Play (Android)", "App Store": "App Store (iOS)"}[x])
    if store == "App Store":
        st.markdown("**Tra cứu app iOS** — tìm trực tiếp trên App Store (Mỹ) theo tên, hoặc dán link apps.apple.com.")
        text = st.text_input("Tên app, nhà phát triển, link App Store hoặc id", key="lookup_q",
                             placeholder="vd: usgard, https://apps.apple.com/us/app/…/id123456789")
        if text.strip():
            import ios
            ios.page(text)
        return
    st.markdown("**Tra cứu app** — tìm trong dữ liệu đã quét, hoặc dán link / app id Google Play để lấy ngay.")
    text = st.text_input("Tên app, nhà phát triển, app id hoặc link Play", key="lookup_q",
                         placeholder="vd: vedasky, com.example.app, https://play.google.com/store/apps/details?id=…")
    if not text.strip():
        return
    if "apps.apple.com" in text:
        st.info("Đây là link App Store, hãy chọn **App Store (iOS)** ở trên.")
        return
    import re
    m = re.search(r"id=([\w.]+)", text) or re.fullmatch(r"\s*([a-zA-Z]\w*(?:\.\w+)+)\s*", text)
    df = data.apps()
    if m:
        app_id = m.group(1)
        if (df["app_id"] == app_id).any():
            open_app(app_id)
        if st.button(f"Lấy dữ liệu {app_id} từ Google Play", type="primary"):
            import collect
            import db
            con = data.write_con()
            try:
                res = collect.fetch_detail(app_id)
            except Exception as e:
                st.error(f"Không lấy được: {e}")
                return
            if not res:
                st.error("Không tìm thấy app này trên Google Play (US).")
                return
            d, _ = res
            rel = collect.parse_released(d.get("released"))
            db.upsert_app(con, d, rel.isoformat() if rel else None, "lookup", 9)
            db.insert_snapshot(con, d)
            con.commit()
            con.close()
            st.cache_data.clear()
            open_app(app_id)
        return
    f = df[df["title"].str.contains(text, case=False, na=False)
           | df["developer"].str.contains(text, case=False, na=False)].sort_values("installs", ascending=False)
    st.caption(f"{len(f)} app khớp · bấm vào tên app (hoặc ô bất kỳ trên dòng) để xem phân tích bên phải")
    if f.empty:
        st.info("Không thấy trong dữ liệu Google Play đã quét. Nếu là app iPhone, chọn **App Store (iOS)** ở trên; "
                "nếu là app Android, dán link hoặc app id Google Play để lấy ngay.")
    v3.master_detail(f.head(200), "lookup_tbl", ["icon", "title", "developer", "genre", "installs", "per_day",
                                                 "age_days", "opportunity", "emerging", "score", "warn"],
                     TABLE_COLS, height=560)


# ---------------------------------------------------------------- 8. Hệ thống

def page_system():
    import envfile
    header()
    cnt = data.counts()
    c = st.columns(7)
    for col, (label, k) in zip(c, [("App", "apps"), ("Snapshot", "snaps"), ("Ngày dữ liệu", "days"),
                                   ("Từ khóa đã tìm", "kws"), ("Gợi ý tìm kiếm", "sugs"),
                                   ("Tín hiệu", "sigs"), ("Thẻ ý tưởng", "ideas")]):
        col.metric(label, f"{int(cnt[k]):,}")

    st.subheader("Lịch chạy tự động")
    try:
        out = subprocess.run(["schtasks", "/Query", "/TN", "PlayScoutDaily", "/FO", "LIST"],
                             capture_output=True, text=True, timeout=10)
        ok = out.returncode == 0
    except Exception:
        ok = False
    if ok:
        st.success("Đã đăng ký tác vụ PlayScoutDaily (6:00 mỗi sáng).")
        st.code(out.stdout.strip(), language=None)
    else:
        st.warning("Chưa đăng ký lịch chạy 6:00 sáng. Cần chọn người dùng Windows rồi chạy "
                   "`scheduler\\register_task.ps1`.")

    st.subheader("Nguồn dữ liệu & khóa")
    keys = [("Google Play (quét app, review, gợi ý tìm kiếm)", True, "không cần khóa"),
            ("Hacker News", True, "không cần khóa"),
            ("Claude (viết ý tưởng, nghiên cứu)", bool(envfile.get("ANTHROPIC_API_KEY")),
             "ANTHROPIC_API_KEY hoặc `ant auth login`"),
            ("Reddit", bool(envfile.get("REDDIT_CLIENT_ID") and envfile.get("REDDIT_CLIENT_SECRET")),
             "REDDIT_CLIENT_ID / SECRET"),
            ("Product Hunt", bool(envfile.get("PRODUCTHUNT_TOKEN")), "PRODUCTHUNT_TOKEN"),
            ("YouTube", bool(envfile.get("YOUTUBE_API_KEY")), "YOUTUBE_API_KEY")]
    st.dataframe(pd.DataFrame(keys, columns=["Nguồn", "Sẵn sàng", "Cần"]), hide_index=True, width="stretch",
                 column_config={"Sẵn sàng": st.column_config.CheckboxColumn()})
    st.caption("Hướng dẫn tạo khóa: SETUP_KEYS.md. Khóa chỉ để trong file .env trên máy.")

    st.subheader("Các lượt quét")
    st.dataframe(data.runs(), hide_index=True, width="stretch")

    st.subheader("Log gần nhất")
    logs = sorted((ROOT / "logs").glob("run_*.log"))
    if logs:
        lines = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()
        st.caption(logs[-1].name)
        st.code("\n".join(lines[-60:]), language=None)
    if st.button("Xóa cache dashboard"):
        st.cache_data.clear()
        st.rerun()


# ---------------------------------------------------------------- 9. Ý tưởng


STATUSES = ["mới", "lưu", "đang nghiên cứu", "đã kiểm chứng", "đang làm", "bỏ"]
SCORE_NAMES = [("s_demand", "Nhu cầu"), ("s_pain", "Bức xúc"), ("s_gap", "Khoảng trống"),
               ("s_build", "Dễ làm"), ("s_money", "Kiếm tiền")]
SOURCE_LABEL = {"reddit": "Reddit", "hn": "Hacker News", "producthunt": "Product Hunt",
                "youtube": "YouTube", "play_review": "Review Play"}


def _verdict_badge(rep):
    if not rep:
        return ""
    v = rep.get("verdict", "")
    color = {"Nên làm": "green", "Cân nhắc": "orange", "Không nên": "red"}.get(v, "gray")
    return f" :{color}-badge[{v}]"


GAME_GENRES = {"Action", "Adventure", "Arcade", "Board", "Card", "Casino", "Casual", "Puzzle", "Racing",
               "Role Playing", "Simulation", "Sports", "Strategy", "Trivia", "Word", "Music", "Educational"}
STATUS_COLOR = {"mới": "blue", "lưu": "gray", "đang nghiên cứu": "orange", "đã kiểm chứng": "green",
                "đang làm": "violet", "bỏ": "red"}
ORIGIN_LABEL = {"research": "nghiên cứu theo yêu cầu", "brief": "từ app", "auto": "tự đề xuất"}


def idea_meta(r):
    """(icon url, 'Game'|'App') cho thẻ: lấy từ app gốc, nếu không có thì từ đối thủ đầu tiên / thể loại."""
    app_id = v3.idea_app_id(r)
    icon, kind = None, None
    rep = r["report"] or {}
    if app_id and str(app_id).startswith("ios:"):
        icon, kind = rep.get("icon"), ("Game" if rep.get("is_game") else "App")
    elif app_id:
        icon, kind = data.app_icons().get(app_id, (None, None))
    comps = r["competitors"] or []
    if not icon and comps:
        icon = next((c.get("icon") for c in comps if c.get("icon")), None)
    if kind not in ("Game", "App"):
        kind = "Game" if (r["category"] or "") in GAME_GENRES else "App"
    return icon, kind


def render_idea(r, expanded=False, key_prefix="idea"):
    rep = r["report"]
    icon, kind = idea_meta(r)
    with st.container(border=True, key=f"card_{kind.lower()}_{key_prefix}_{r['id']}"):
        top = st.columns([1, 9, 2], vertical_alignment="center")
        if icon:
            top[0].image(icon, width=64)
        else:
            top[0].markdown(":material/sports_esports:" if kind == "Game" else ":material/apps:")
        kb = (":violet-badge[:material/sports_esports: Game]" if kind == "Game"
              else ":blue-badge[:material/smartphone: App]")
        sb = f":{STATUS_COLOR.get(r['status'] or 'mới', 'gray')}-badge[{r['status'] or 'mới'}]"
        if str(v3.idea_app_id(r) or "").startswith("ios:"):
            kb += " :gray-badge[:material/phone_iphone: iOS]"
        top[1].markdown(f"#### {r['title']}\n{kb} {sb}{_verdict_badge(rep)}"
                        + (" :green-badge[:material/auto_awesome: AI]" if (rep or {}).get("ai") else "")
                        + (" :orange-badge[:material/phone_iphone: Mockup]" if (rep or {}).get("mockup") else ""))
        top[1].caption(f"{r['category'] or ''} · {r['day']} · {ORIGIN_LABEL.get(r['origin'], 'tự đề xuất')}")
        sc_ = r["score"]
        top[2].metric("Điểm", "–" if sc_ is None or pd.isna(sc_) else int(sc_),
                      help="Thang 100" if sc_ is not None and not pd.isna(sc_) else
                      "Thẻ từ app iOS chưa có điểm (Apple không công bố lượt tải). Xem Phân tích AI.")
        st.markdown(r["one_liner"] or "")
        sc = st.columns(5) if r.get("origin") != "brief" else []
        for col, (k, name) in zip(sc, SCORE_NAMES):
            v = 0 if r[k] is None or pd.isna(r[k]) else r[k]
            col.progress(v / 5, text=f"{name} {v:.1f}/5")

        with st.expander("Chi tiết, đối thủ, bằng chứng", expanded=expanded):
            a, b = st.columns(2)
            a.markdown(f"**Vấn đề:** {r['problem'] or ''}")
            a.markdown(f"**Người dùng:** {r['target_user'] or ''}")
            a.markdown(f"**Khác biệt:** {r['differentiation'] or ''}")
            a.markdown(f"**Kiếm tiền:** {r['monetization'] or ''}")
            b.markdown("**Tính năng MVP:**\n" + "\n".join(f"- {m}" for m in (r["mvp"] or [])))
            b.markdown(f"**Độ khó cho 1 người:** {r['build_difficulty']}/5 · "
                       f"**Từ khóa:** {', '.join(r['keywords'] or [])}")

            if rep and rep.get("brief"):
                import brief as _brief
                st.markdown("---")
                st.markdown(_brief.to_markdown(rep["brief"]))
                st.code(_brief.to_prompt(rep["brief"]), language="markdown", height=240)
            elif rep:
                st.markdown("---")
                st.markdown(f"**Tóm tắt nghiên cứu:** {rep.get('summary', '')}")
                st.markdown(f"**Nhu cầu:** {rep.get('demand_notes', '')}")
                if rep.get("top_complaints"):
                    st.markdown("**Người dùng chê đối thủ:**")
                    st.dataframe(pd.DataFrame(rep["top_complaints"]).rename(
                        columns={"issue": "Vấn đề", "how_common": "Mức độ", "example_quote": "Trích review"}),
                        hide_index=True, width="stretch")
                g1, g2 = st.columns(2)
                g1.markdown("**Khoảng trống:**\n" + "\n".join(f"- {x}" for x in rep.get("gaps", [])))
                g2.markdown("**Rủi ro:**\n" + "\n".join(f"- {x}" for x in rep.get("risks", [])))

            comps = pd.DataFrame(r["competitors"] or [])
            if len(comps):
                st.markdown("**Đối thủ**")
                cols = [c for c in ["icon", "store", "title", "installs", "ratings", "score", "low_share",
                                    "ads", "iap", "released", "url"] if c in comps.columns]
                st.dataframe(comps[cols], hide_index=True, width="stretch", column_config={
                    "icon": st.column_config.ImageColumn("", width="small"),
                    "store": "Cửa hàng", "title": "Tên",
                    "installs": st.column_config.NumberColumn("Lượt cài", format="compact"),
                    "ratings": st.column_config.NumberColumn("Đánh giá", format="compact"),
                    "score": st.column_config.NumberColumn("Điểm", format="%.2f"),
                    "low_share": st.column_config.NumberColumn("% 1–2★", format="percent"),
                    "ads": "QC", "iap": "IAP", "released": "Ra mắt",
                    "url": st.column_config.LinkColumn("Link", display_text="mở")})

            ev = data.signals_by_ids(r["evidence"] or [])
            disc = pd.DataFrame((rep or {}).get("discussions") or [])
            if len(ev) or len(disc):
                st.markdown("**Bằng chứng**")
            if len(ev):
                ev["nguồn"] = ev["source"].map(SOURCE_LABEL).fillna(ev["source"])
                st.dataframe(ev[["nguồn", "community", "title", "body", "score", "url"]].head(40),
                             hide_index=True, width="stretch", column_config={
                                 "community": "Nơi đăng", "title": "Tiêu đề", "body": "Nội dung",
                                 "score": "Điểm", "url": st.column_config.LinkColumn("Link", display_text="mở")})
            if len(disc):
                st.dataframe(disc, hide_index=True, width="stretch", column_config={
                    "source": "Nguồn", "title": "Tiêu đề", "body": "Nội dung", "score": "Điểm",
                    "url": st.column_config.LinkColumn("Link", display_text="mở")})

        v3.ai_section(r, key_prefix)
        st.markdown('<div class="ps-sep"></div>', unsafe_allow_html=True)
        c1, c2 = st.columns([3, 4])
        status = c1.segmented_control("Trạng thái", STATUSES, default=r["status"] or "mới",
                                      key=f"{key_prefix}_st_{r['id']}")
        notes = c2.text_input("Ghi chú", value=r["notes"] or "", key=f"{key_prefix}_nt_{r['id']}",
                              placeholder="Ghi chú của bạn…")
        b = st.columns([1, 1, 3], vertical_alignment="center")
        if b[0].button("Lưu", key=f"{key_prefix}_sv_{r['id']}", type="primary", icon=":material/save:",
                       width="stretch"):
            data.update_idea(int(r["id"]), status=status or "mới", notes=notes)
            st.toast("Đã lưu")
            st.rerun()
        with b[1].popover("Xóa", icon=":material/delete:", width="stretch", help="Xóa thẻ này"):
            st.markdown(f"Xóa hẳn thẻ **{r['title']}**? Phân tích AI và mockup trong thẻ cũng mất, "
                        "không khôi phục được.")
            if st.button("Xóa vĩnh viễn", key=f"{key_prefix}_del_{r['id']}", type="primary",
                         icon=":material/delete_forever:", width="stretch"):
                data.delete_idea(int(r["id"]))
                st.toast(f"Đã xóa thẻ {r['title']}")
                st.rerun()


def page_ideas():
    ui.title("Ý tưởng")
    df = data.ideas_df()
    if df.empty:
        st.info("Chưa có thẻ ý tưởng nào. Thẻ được viết tự động mỗi sáng khi có khóa Claude và tín hiệu "
                "(xem trang Tín hiệu), hoặc vào trang Nghiên cứu để phân tích một ý tưởng của bạn.")
        return
    c = st.columns(4)
    c[0].metric("Thẻ hôm nay", int((df["day"] == df["day"].max()).sum()))
    c[1].metric("Đang lưu", int((df["status"] == "lưu").sum()))
    c[2].metric("Nghiên cứu / kiểm chứng / đang làm",
                int(df["status"].isin(["đang nghiên cứu", "đã kiểm chứng", "đang làm"]).sum()))
    c[3].metric("Tổng thẻ", len(df))

    with st.container(border=True):
        kind_pick = ui.seg("Loại", ["Tất cả", "App", "Game"], "idea_kind")
        f = st.columns([3, 2, 2, 3])
        with f[0]:
            sts = ui.multi("Trạng thái", STATUSES, "idea_sts", default=["mới", "lưu", "đang nghiên cứu", "đã kiểm chứng", "đang làm"])
        min_score = f[1].slider("Điểm tối thiểu", 0, 100, 0)
        origin = f[2].segmented_control("Nguồn", ["tự đề xuất", "nghiên cứu", "brief"], selection_mode="multi",
                                        default=["tự đề xuất", "nghiên cứu", "brief"])
        text = f[3].text_input("Tìm")
    m = df[df["status"].isin(sts) & (df["score"].fillna(0) >= min_score)]
    org = {"tự đề xuất": "auto", "nghiên cứu": "research", "brief": "brief"}
    m = m[m["origin"].isin([org[o] for o in (origin or [])])]
    if text:
        m = m[m["title"].str.contains(text, case=False, na=False)
              | m["one_liner"].str.contains(text, case=False, na=False)]
    if kind_pick in ("App", "Game"):
        m = m[[idea_meta(r)[1] == kind_pick for _, r in m.iterrows()]]
    st.caption(f"{len(m)} thẻ · xếp theo ngày rồi điểm")
    for _, r in m.head(60).iterrows():
        render_idea(r)


# ---------------------------------------------------------------- 8. Nghiên cứu ý tưởng

def page_research():
    ui.title("Nghiên cứu ý tưởng")
    st.caption("Gõ một ý tưởng bất kỳ. Tool tìm đối thủ trên Google Play + App Store, đọc review 1–2 sao "
               "của đối thủ lớn, tìm thảo luận trên Hacker News/Reddit, rồi Claude viết báo cáo và chấm điểm. "
               "Mất khoảng 1–3 phút.")
    with st.form("research_form"):
        text = st.text_area("Ý tưởng", placeholder="vd: app nhắc uống thuốc cho người già, có báo cho con cái")
        go = st.form_submit_button("Nghiên cứu", type="primary")
    with st.expander("📈 Xu hướng tìm kiếm (Google Trends)"):
        tk = st.text_input("Từ khóa tiếng Anh, cách nhau dấu phẩy (tối đa 5)", placeholder="habit tracker, prayer app",
                           key="tr_kw")
        v3.trends_box([k.strip() for k in tk.split(",")] if tk else [], "research")
    if go and text.strip():
        import research
        with st.status("Đang nghiên cứu…", expanded=True) as s:
            try:
                idea_id = research.run(text.strip(), progress=st.write)
                s.update(label="Xong", state="complete")
                st.session_state["last_research"] = idea_id
                data.ideas_df.clear()
            except Exception as e:
                s.update(label="Lỗi", state="error")
                st.error(f"Không nghiên cứu được: {e}")
                st.caption("Nếu lỗi về khóa: chạy `ant auth login` hoặc điền ANTHROPIC_API_KEY vào file .env.")
    df = data.ideas_df()
    res = df[df["origin"] == "research"]
    last = st.session_state.get("last_research")
    if last is not None and (res["id"] == last).any():
        st.subheader("Kết quả")
        render_idea(res[res["id"] == last].iloc[0], expanded=True, key_prefix="last")
    if len(res):
        st.subheader("Các lần nghiên cứu trước")
        for _, r in res[res["id"] != last].head(20).iterrows():
            render_idea(r, key_prefix="old")


# ---------------------------------------------------------------- 9. Tín hiệu

def page_signals():
    import envfile
    ui.title("Tín hiệu")
    st.caption("Dữ liệu thô dùng để viết thẻ ý tưởng: người dùng xin app, chê app, sản phẩm mới ra.")
    keys = {"Hacker News": True, "Review Google Play": True,
            "Reddit": bool(envfile.get("REDDIT_CLIENT_ID") and envfile.get("REDDIT_CLIENT_SECRET")),
            "Product Hunt": bool(envfile.get("PRODUCTHUNT_TOKEN")),
            "YouTube": bool(envfile.get("YOUTUBE_API_KEY")),
            "Claude (ANTHROPIC_API_KEY)": bool(envfile.get("ANTHROPIC_API_KEY"))}
    st.markdown("**Trạng thái nguồn:** " + " · ".join(
        f"{'✅' if ok else '⚪'} {name}" for name, ok in keys.items()))
    st.caption("⚪ = chưa có khóa trong file .env (Claude cũng có thể dùng `ant auth login` thay cho khóa).")

    days = st.slider("Số ngày gần nhất", 1, 60, 14)
    sg = data.signals_df(days)
    if sg.empty:
        st.info("Chưa có tín hiệu. Chạy `ideas.py --signals-only` hoặc đợi lượt chạy sáng mai.")
        return
    sg["nguồn"] = sg["source"].map(SOURCE_LABEL).fillna(sg["source"])
    cnt = sg.groupby(["fetched_day", "nguồn"]).size().reset_index(name="số tín hiệu")
    st.plotly_chart(px.bar(cnt, x="fetched_day", y="số tín hiệu", color="nguồn", height=280,
                           labels={"fetched_day": ""}), width="stretch")
    f = st.columns([3, 2, 3])
    with f[0]:
        srcs = ui.multi("Nguồn", sorted(sg["nguồn"].unique()), "sg_src", default=sorted(sg["nguồn"].unique()))
    with f[1]:
        kinds = ui.multi("Loại", sorted(sg["kind"].dropna().unique()), "sg_kind",
                         default=sorted(sg["kind"].dropna().unique()))
    text = f[2].text_input("Tìm trong nội dung")
    v = sg[sg["nguồn"].isin(srcs) & sg["kind"].isin(kinds)]
    if text:
        v = v[v["title"].str.contains(text, case=False, na=False) | v["body"].str.contains(text, case=False, na=False)]
    st.caption(f"{len(v):,} tín hiệu · loại: request = xin app, complaint = chê app, launch = sản phẩm mới")
    st.dataframe(v[["fetched_day", "nguồn", "kind", "community", "title", "body", "score", "comments",
                    "used_in_ideas", "url"]].head(2000), hide_index=True, width="stretch", height=650,
                 column_config={"fetched_day": "Ngày", "kind": "Loại", "community": "Nơi đăng",
                                "title": "Tiêu đề", "body": "Nội dung", "score": "Điểm",
                                "comments": "Bình luận", "used_in_ideas": st.column_config.CheckboxColumn("Đã dùng"),
                                "url": st.column_config.LinkColumn("Link", display_text="mở")})


# ---------------------------------------------------------------- điều hướng

def _page(fn, title, icon, url=None, default=False):
    return st.Page(fn, title=title, icon=f":material/{icon}:", url_path=url, default=default)


PAGES["overview"] = _page(page_overview, "Tổng quan", "dashboard", default=True)
PAGES["feed"] = _page(feed.page, "Bảng tin", "newspaper", "bang-tin")
PAGES["emerging"] = _page(page_emerging, "App mới nổi", "trending_up", "moi-noi")
PAGES["softlaunch"] = _page(page_softlaunch, "Soft launch", "rocket_launch", "soft-launch")
PAGES["charts"] = _page(v3.page_charts, "Top chart", "leaderboard", "top-chart")
PAGES["niches"] = _page(page_niches, "Ngách & đề xuất", "category", "ngach")
PAGES["keywords"] = _page(page_keywords, "Từ khóa", "tag", "tu-khoa")
PAGES["devs"] = _page(page_devs, "Nhà phát triển", "apartment", "nha-phat-trien")
PAGES["lookup"] = _page(page_lookup, "Tra cứu", "search", "tra-cuu")
PAGES["detail"] = _page(page_detail, "Chi tiết app", "smartphone", "app")
_nw = len(data.watchlist())
PAGES["watch"] = _page(v3.page_watch, f"Theo dõi ({_nw})" if _nw else "Theo dõi", "visibility", "theo-doi")
PAGES["solo"] = _page(solo.page, "Đề xuất làm", "recommend", "de-xuat")
PAGES["ideas"] = _page(page_ideas, "Thẻ ý tưởng", "lightbulb", "y-tuong")
PAGES["miner"] = _page(v3.page_miner, "Review Miner", "reviews", "review-miner")
PAGES["research"] = _page(page_research, "Nghiên cứu ý tưởng", "science", "nghien-cuu")
PAGES["signals"] = _page(page_signals, "Tín hiệu", "sensors", "tin-hieu")
PAGES["settings"] = _page(v3.page_settings, "Cài đặt & nguồn", "tune", "cai-dat")
PAGES["system"] = _page(page_system, "Hệ thống", "monitor_heart", "he-thong")

nav = st.navigation({
    "Thị trường": [PAGES[k] for k in ("overview", "feed", "emerging", "softlaunch", "charts", "niches", "keywords", "devs",
                                      "lookup", "detail")],
    "Ý tưởng": [PAGES[k] for k in ("solo", "watch", "ideas", "miner", "research", "signals")],
    "Khác": [PAGES["settings"], PAGES["system"]],
}, position="sidebar", expanded=True)
st.session_state["_pages"] = PAGES
st.session_state["_page_title"] = nav.title


def _sidebar_info():
    try:
        import ideas
        con = data.write_con()
        cost, cap = ideas.month_cost(con), ideas.budget(con)
        con.close()
    except Exception:
        cost, cap = 0.0, 5.0
    r = data.runs()
    upd = pd.to_datetime(r.iloc[0]["finished"]).strftime("%H:%M · %d/%m") if len(r) else None
    return cost, cap, upd


ui.sidebar(["/"] + [f"/{p.url_path}" for p in PAGES.values() if p.url_path], *_sidebar_info())
if st.session_state.pop("_go_lookup", False):
    st.switch_page(PAGES["lookup"])
nav.run()
