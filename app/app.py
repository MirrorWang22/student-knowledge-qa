# -*- coding: utf-8 -*-
"""
学生知识问答系统 · Streamlit 主入口
侧边栏按身份显示可访问的页面。
运行：streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
from common import course_selector, ensure_db
from auth import current_user, logout, nav_pages, ROLE_LABEL
from theme import apply_theme

_FAVICON = Path(__file__).resolve().parent / "assets" / "favicon.svg"

st.set_page_config(
    page_title="课程问答助手",
    page_icon=str(_FAVICON),
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
ensure_db()
u = current_user()

# ---------- 按身份动态构建导航 ----------
pages = [st.Page(path, title=title, icon=icon) for title, icon, path in nav_pages(u)]
pg = st.navigation(pages, position="hidden")
# 登录成功后直达角色默认页
if st.session_state.pop("_just_logged_in", False) and u:
    st.switch_page("pages/0_课程管理.py" if u["role"] == "teacher" else "pages/2_课程问答.py")

if u:
    with st.sidebar:
        st.markdown(
            '<div class="brand-block"><div class="brand-logo"></div>课程问答助手</div>',
            unsafe_allow_html=True,
        )
        if u["role"] == "student" or (u["role"] == "teacher" and pg.title in ("课程管理", "上传建库")):
            with st.container(key="course_scope"):
                course_selector()
        for page in pages:
            with st.container(key="active_page" if page == pg else None):
                st.page_link(page, use_container_width=True)
        st.divider()
        with st.popover("系统设置", icon=":material/settings:", use_container_width=True):
            if st.session_state.get("_settings_view") == "me":
                st.markdown(
                    '<div class="settings-user-card">'
                    f'<div><b>{u["name"]}</b></div>'
                    f'<div class="role">{ROLE_LABEL.get(u["role"], u["role"])} · {u["account"]}</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                if st.button("返回", key="set_back", use_container_width=True):
                    st.session_state.pop("_settings_view", None)
                    st.rerun()
            else:
                if st.button("我的", key="set_me", use_container_width=True):
                    st.session_state["_settings_view"] = "me"
                    st.rerun()
                if st.button("切换账号", key="set_switch", use_container_width=True):
                    logout()
                    st.session_state.pop("_settings_view", None)
                    st.rerun()
                if st.button("退出登录", key="set_logout", use_container_width=True):
                    logout()
                    st.session_state.pop("_settings_view", None)
                    st.rerun()

pg.run()
