# -*- coding: utf-8 -*-
"""登录鉴权：会话状态、角色权限、页面访问控制。"""
from __future__ import annotations

import streamlit as st

from modules import database as db

ROLE_LABEL = {"teacher": "老师", "student": "学生"}


def current_user() -> dict | None:
    """当前登录用户；会话失效（如用户被删）返回 None。

    登录态只存 session_state——它是按浏览器标签页隔离的：每个标签页有自己
    的会话，同一标签页刷新会保留，不同标签页互不干扰。这样同一链接下可以
    同时登录老师与学生（例如一个标签页老师、另一个标签页学生）。"""
    uid = st.session_state.get("user_id")
    if not uid:
        return None
    u = db.get_user(uid)
    if u is None:
        st.session_state.pop("user_id", None)
        return None
    return u


def render_login_form():
    """渲染登录表单（仅表单控件，不含外层卡片），登录成功自动 rerun。"""
    role = st.radio(
        "选择身份",
        ["teacher", "student"],
        format_func=lambda x: "老师" if x == "teacher" else "学生",
        horizontal=True,
    )
    account_label = "工号" if role == "teacher" else "学号"
    with st.form("login_form", clear_on_submit=False):
        account = st.text_input(account_label, placeholder=f"输入你的{account_label}")
        name = st.text_input("姓名", placeholder="输入你的真实姓名")
        submit = st.form_submit_button("登录 / 首次建档", type="primary", use_container_width=True)
        if submit:
            try:
                res = db.login_or_create(role, account.strip(), name.strip())
                uid = res["user"]["user_id"]
                st.session_state["user_id"] = uid
                st.session_state["_just_logged_in"] = True
                if res["is_new"]:
                    st.success(f"建档成功，欢迎 {name}！")
                else:
                    st.success(f"欢迎回来，{name}！")
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def render_login_modal():
    """登录页复用侧栏品牌标识。"""
    with st.container(key="login_card"):
        st.markdown(
            '<div class="brand-block"><div class="brand-logo"></div>课程问答助手</div>'
            '<div class="login-modal-title">登录</div>',
            unsafe_allow_html=True,
        )
        render_login_form()


def require_login():
    """页面级拦截：未登录则弹出登录弹窗并 stop。返回当前用户。"""
    u = current_user()
    if not u:
        render_login_modal()
        st.stop()
    return u


def require_role(*roles: str):
    """角色级拦截：身份不符则静默重定向到自己的首页，不展现页面内容。返回当前用户。

    这样做的目的是让不同身份看到的页面集合完全隔离——越权访问（例如老师
    直接在地址栏输入学生页 URL）不会渲染任何内容，而是被送回首页，从而
    彻底不暴露对方专属的功能块。"""
    u = require_login()
    if u["role"] not in roles:
        try:
            home_page = "pages/0_课程管理.py" if u["role"] == "teacher" else "pages/2_课程问答.py"
            st.switch_page(home_page)
        except Exception:
            # 独立加载单页（如测试）时导航未注册，跳转会失败；此时至少保证不渲染越权内容
            pass
        st.stop()
    return u


def nav_pages(user: dict | None) -> list[tuple[str, str | None, str]]:
    """按身份返回可见页面 (title, icon, 相对路径)。未登录仅首页。
    教师侧严格对齐原型图：课程管理 / 上传建库 / 学情分析（系统设置按原型仅占位）。"""
    home = ("首页", None, "pages/_首页.py")
    if not user:
        return [home]
    if user["role"] == "teacher":
        return [
            ("课程管理", ":material/menu_book:", "pages/0_课程管理.py"),
            ("上传建库", ":material/cloud_upload:", "pages/1_上传建库.py"),
            ("学情分析", ":material/bar_chart:", "pages/3_学情看板.py"),
        ]
    return [
        ("课程问答", ":material/forum:", "pages/2_课程问答.py"),
        ("错题库", ":material/bookmarks:", "pages/4_错题库.py"),
    ]


def logout():
    """退出登录，仅清理当前标签页的会话状态。"""
    for k in list(st.session_state.keys()):
        if k in ("user_id", "messages", "last_log_id", "chat_course_id",
                 "current_course_id", "pending", "pending_query", "deleted_idx", "confirm_del",
                 "_just_logged_in", "_course_select", "course_uploads", "_flash", "course_error",
                 "review_open", "review_scope"):
            st.session_state.pop(k, None)
