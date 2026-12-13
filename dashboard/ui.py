"""Khung giao diện chung: sáng/tối, menu trái, ô tìm kiếm, nút chọn hiện sẵn thay dropdown.

Màu sáng/tối định nghĩa trong .streamlit/config.toml ([theme.light] / [theme.dark]).
Icon: Material Symbols có sẵn trong Streamlit (Apache 2.0, không cần ghi nguồn).
"""
import json
from pathlib import Path

import plotly.express as px
import streamlit as st

ASSETS = Path(__file__).resolve().parent / "assets"

CSS = """
<style>
section[data-testid="stSidebar"]{width:252px !important;min-width:252px !important}
.block-container{padding-top:4.2rem;padding-bottom:3rem;max-width:1680px}
[data-testid="stMetricValue"]{font-family:'JetBrains Mono',ui-monospace,monospace;font-variant-numeric:tabular-nums}
[data-testid="stMetric"] label p{font-size:12.5px;opacity:.8}
[data-testid="stMetric"]{border:1px solid rgba(127,127,127,.22);border-radius:12px;padding:12px 16px;background:rgba(127,127,127,.05)}
[data-testid="stButtonGroup"]>div{flex-wrap:wrap !important;overflow:visible !important;row-gap:4px}
[data-testid="stMetricValue"]>div{font-size:clamp(1.15rem,1.9vw,1.85rem)}
h1{letter-spacing:-.01em;font-size:1.75rem !important;padding-top:0 !important}
.ps-sub{font-size:13px;opacity:.72;margin:-.5rem 0 .6rem}
.ps-foot{font-size:12px;opacity:.75;line-height:1.6}
.ps-bar{height:6px;border-radius:3px;background:rgba(127,127,127,.22);margin:4px 0 6px}
.ps-bar>div{height:6px;border-radius:3px;background:#3DD68C}

[class*="st-key-card_game"]{border-left:4px solid #8B5CF6 !important;}
[class*="st-key-card_app"]{border-left:4px solid #3B82F6 !important;}
[class*="st-key-card_"] [data-testid="stImage"] img{border-radius:14px;}
[class*="st-key-card_"] h4{margin:0 0 .2rem 0;padding:0;}
.ps-sep{border-top:1px dashed var(--ps-border, rgba(128,128,128,.25));margin:.4rem 0 .2rem;}
</style>
"""


def is_dark():
    return st.context.theme.type != "light"


def setup():
    """Gọi 1 lần đầu mỗi lượt chạy: CSS chung + màu biểu đồ theo giao diện."""
    st.html(CSS)
    px.defaults.template = "plotly_dark" if is_dark() else "plotly_white"
    logo = ASSETS / ("logo-dark.svg" if is_dark() else "logo-light.svg")
    st.logo(str(logo), size="large", icon_image=str(ASSETS / "mark.svg"))


def _switch_theme(name, paths):
    """Streamlit lưu lựa chọn giao diện trong localStorage theo từng đường dẫn trang; ghi cho mọi trang rồi tải lại."""
    keys = json.dumps([f"stActiveTheme-{p}-v2" for p in paths])
    st.html(f"<script>for (const k of {keys}) localStorage.setItem(k, JSON.stringify({json.dumps(name)}));"
            "window.location.reload();</script>", unsafe_allow_javascript=True)


def sidebar(paths, cost=None, cap=None, updated=None):
    """Ô tìm kiếm, nút Sáng/Tối và chân menu (chi phí Claude, giờ cập nhật)."""
    with st.sidebar:
        st.text_input("Tìm", key="global_q", placeholder="Tìm app, nhà phát triển, link Play…",
                      label_visibility="collapsed", icon=":material/search:", on_change=_queue_search)
        opts = {"Light": ":material/light_mode: Sáng", "Dark": ":material/dark_mode: Tối"}
        cur = "Dark" if is_dark() else "Light"
        pick = st.segmented_control("Giao diện", list(opts), format_func=opts.get, default=cur,
                                    key="theme_pick", label_visibility="collapsed", width="stretch")
        if pick and pick != cur:
            _switch_theme(pick, paths)
        if cap:
            pct = min(cost / cap, 1) if cap else 0
            st.html(f"<div class='ps-foot'>Chi phí Claude tháng này: <b>${cost:.2f}</b> / ${cap:.0f}"
                    f"<div class='ps-bar'><div style='width:{max(pct * 100, 2):.0f}%'></div></div>"
                    + (f"Cập nhật dữ liệu: {updated}" if updated else "") + "</div>")


def _queue_search():
    q = st.session_state.get("global_q", "").strip()
    if q:
        st.session_state["lookup_q"] = q
        st.session_state["_go_lookup"] = True
    st.session_state["global_q"] = ""


def title(text, sub=None):
    st.title(text)
    if sub:
        st.html(f"<div class='ps-sub'>{sub}</div>")


# ---------------------------------------------------------------- nút chọn thay dropdown

def seg(label, options, key, default=None, fmt=None, help=None):
    """Chọn 1 trong vài lựa chọn, hiện sẵn tất cả (không cần mở dropdown). Luôn có giá trị."""
    options = list(options)
    if default is None:
        default = options[0]
    v = st.segmented_control(label, options, default=default, key=key, format_func=fmt or str, help=help)
    return v if v is not None else default


def multi(label, options, key, default=None, fmt=None, help=None):
    """Chọn nhiều, dạng nút tròn bấm bật/tắt."""
    return st.pills(label, list(options), selection_mode="multi", default=default, key=key,
                    format_func=fmt or str, help=help) or []


def one(label, options, key, default=None, fmt=None, help=None):
    """Chọn 1, dạng nút tròn (dùng khi nhiều lựa chọn, tự xuống dòng)."""
    options = list(options)
    if default is None:
        default = options[0]
    v = st.pills(label, options, default=default, key=key, format_func=fmt or str, help=help)
    return v if v is not None else default
