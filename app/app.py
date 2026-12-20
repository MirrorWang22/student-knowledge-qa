# -*- coding: utf-8 -*-
"""
学生知识问答系统 · Streamlit 主入口
按登录身份动态构建导航：老师只见老师页，学生只见学生页。
运行：streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
from common import ensure_db, course_selector
from auth import current_user, logout, ROLE_LABEL, nav_pages
from theme import apply_theme

_FAVICON = Path(__file__).resolve().parent / "assets" / "favicon.svg"

st.set_page_config(
    page_title="学生知识问答系统",
    page_icon=str(_FAVICON),
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()
ensure_db()
u = current_user()

# ---------- 侧边栏公共区（所有页面共享）----------
with st.sidebar:
    st.markdown("## 课程助学")
    st.caption("基于课程资料的答疑与学情分析")
    st.divider()
    if u:
        st.markdown(f"**{u['name']}** · {ROLE_LABEL.get(u['role'], u['role'])}")
        st.caption(f"{'工号' if u['role']=='teacher' else '学号'}：{u['account']}")
        if st.button("退出登录", use_container_width=True):
            logout()
            st.rerun()
    else:
        st.info("请在页面中的登录框登录")
    st.divider()
    if u:
        st.markdown("**🎯 当前课程**")
        course_selector()
        st.caption("在「课程管理」新建/编辑课程")
        st.divider()
    if u and u["role"] == "teacher":
        st.markdown("""
        **老师使用流程**
        1. 「课程管理」创建课程
        2. 「上传建库」为该课上传资料
        3. 「学情看板」看高频问题与缺口
        """)
    elif u and u["role"] == "student":
        st.markdown("""
        **学生使用流程**
        1. 确认上方「当前课程」是你要学的课
        2. 「课程问答」提问，看带出处的回答
        3. 好问题「收藏」，进「错题库」复习
        """)
    else:
        st.markdown("""
        **使用流程**
        1. 在页面中直接选择身份登录
        2. 老师建课传资料，学生提问与收藏
        """)
    st.divider()
    st.caption("多课程 · 单班级试点 · v0.4")

# ---------- 按身份动态构建导航 ----------
pages = [st.Page(path, title=title, icon=icon) for title, icon, path in nav_pages(u)]
pg = st.navigation(pages)
pg.run()
