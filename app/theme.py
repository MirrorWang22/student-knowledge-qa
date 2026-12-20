# -*- coding: utf-8 -*-
"""全局视觉样式：衬线标题 + 柔和层次，弱化模板感。"""
from __future__ import annotations

import streamlit as st

_CSS = """
<style>
/* 标题：衬线体，书卷气（正文仍用无衬线保证易读） */
h1, h2, h3 {
    font-family: "Noto Serif SC", "Songti SC", "SimSun", "STSong", serif !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em;
    color: #2E2A26;
}
h1 { font-size: 2.0rem !important; }
h2 { font-size: 1.5rem !important; }
h3 { font-size: 1.15rem !important; }

/* 侧边栏品牌区 */
[data-testid="stSidebar"] h2 {
    font-size: 1.45rem !important;
    letter-spacing: 0.06em;
}

/* 弱化分隔线 */
hr {
    border-color: #E4DED1 !important;
    margin: 1rem 0 !important;
}

/* caption 用更柔和的墨灰 */
[data-testid="stCaptionContainer"] {
    color: #7A736A !important;
}

/* info/success/warning 卡片去饱和、圆角收敛 */
[data-testid="stAlert"] {
    border-radius: 6px !important;
}

/* 按钮：细边框、收敛圆角 */
.stButton > button {
    border-radius: 6px !important;
    letter-spacing: 0.02em;
}

/* 主区顶部留白 */
[data-testid="stHeader"] { background: transparent; }
</style>
"""


def apply_theme():
    st.markdown(_CSS, unsafe_allow_html=True)
