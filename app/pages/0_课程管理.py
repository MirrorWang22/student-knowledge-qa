"""教师端课程管理。"""
from datetime import date, datetime
from html import escape
import re
import shutil

import streamlit as st

from auth import require_role
from common import current_course_id, reload_all_courses
from config import course_vector_dir
from modules import database as db
from teacher_ui import heading, panel_title, table_header

require_role("teacher")


@st.dialog("编辑课程")
def edit_course(course):
    cid = course["course_id"]
    with st.form(f"edit_{cid}"):
        name = st.text_input("课程名称", course["name"])
        term = st.text_input("学期", course["term"])
        color = st.color_picker("标识色", course["color"])
        if st.form_submit_button("保存", type="primary"):
            if not name.strip():
                st.error("请填写课程名称")
                return
            db.update_course(cid, name.strip(), term.strip(), color)
            reload_all_courses()
            st.rerun()


@st.dialog("删除课程")
def confirm_delete(course):
    cid = course["course_id"]
    st.write(f"确认删除「{course['name']}」？课程资料、问答记录和向量索引将被删除，无法恢复。")
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("取消"):
            st.rerun()
        if st.button("确认删除", type="primary"):
            if db.delete_course(cid):
                shutil.rmtree(course_vector_dir(cid), ignore_errors=True)
                if st.session_state.get("current_course_id") == cid:
                    st.session_state.current_course_id = db.DEFAULT_COURSE_ID
                st.session_state.get("course_uploads", {}).pop(cid, None)
                reload_all_courses()
            st.rerun()


def switch_course(cid):
    st.session_state.current_course_id = cid


def create_course():
    name = st.session_state.new_name.strip()
    if not name:
        st.session_state.course_error = "请填写课程名称"
        return
    term = (st.session_state.new_term or "").strip()
    switch_course(db.create_course(name, term, st.session_state.new_color))
    st.session_state.new_name = ""
    st.session_state.course_search = ""
    reload_all_courses()


courses = db.courses_with_stats()
current = current_course_id()
today = date.today()
terms = [f"{year} {season}季" for year in range(today.year + 1, today.year - 3, -1)
         for season in ("秋", "春")]
default_term = f"{today.year} " + ("秋季" if today.month >= 8 else "春季")

heading("课程管理", "创建或切换课程，分别管理每门课的教学资料、问答记录和学情数据。")
with st.container(key="desk_create"):
    panel_title("新建课程")
    with st.form("new_course_form", border=False):
        name, term, color, submit = st.columns([1.55, 1, 1, 0.56], vertical_alignment="bottom")
        name.text_input("课程名称", placeholder="请输入课程名称", key="new_name")
        term.selectbox("学期", terms, index=terms.index(default_term),
                       accept_new_options=True, key="new_term")
        # 选项顺序和标识色共用同一份配色表。
        st.html("<style>" + "".join(
            f'.st-key-desk_create [role="radiogroup"] > div:nth-child({i}) label {{ --swatch:{value}; }}'
            for i, value in enumerate(db.COURSE_COLORS, 1)
        ) + "</style>")
        color.radio("标识色", db.COURSE_COLORS, horizontal=True, key="new_color")
        submit.form_submit_button("创建课程", type="primary", icon=":material/add:",
                                  width="stretch", on_click=create_course)
    if error := st.session_state.pop("course_error", None):
        st.error(error)

widths = [23, 15, 15, 17, 13, 17]
with st.container(key="desk_courses", gap=None):
    with st.container(key="list_toolbar"):
        title, search = st.columns([3, 1], vertical_alignment="center")
        with search:
            query = st.text_input("搜索课程名称", placeholder="搜索课程名称", icon=":material/search:",
                                  label_visibility="collapsed", key="course_search").strip().casefold()
        matches = [c for c in courses if query in c["name"].casefold()]
        with title:
            panel_title("我的课程", f"共 {len(matches)} 门")
    table_header("课程名称 学期 已入库资料（份） 最近入库时间 课程切换 操作", widths)
    if not matches:
        st.info("没有匹配的课程，请更换搜索词。")
    for course in sorted(matches, key=lambda c: c["course_id"] != current):
        cid = course["course_id"]
        selected = cid == current
        key = "row_current" if selected else f"row_course_{cid}"
        with st.container(key=key):
            cells = st.columns(widths, gap=None, vertical_alignment="center")
            color = course["color"] if re.fullmatch("#[0-9a-fA-F]{6}", course["color"]) else db.COURSE_COLORS[0]
            cells[0].html(f'<div class="desk-name"><i style="background:{color}"></i>{escape(course["name"])}</div>')
            cells[1].html(escape(course["term"] or "未设置"))
            cells[2].html(str(course["doc_count"]))
            last = course["last_upload"]
            cells[3].html(datetime.fromtimestamp(last).strftime("%Y-%m-%d") if last else "—")
            if selected:
                cells[4].html('<b class="desk-current">✓ 当前课程</b>')
            else:
                cells[4].button("切换课程", key=f"switch_{cid}", on_click=switch_course, args=(cid,))
            with cells[5].container(horizontal=True, vertical_alignment="center", gap="small"):
                if st.button("编辑", key=f"edit_course_{cid}"):
                    edit_course(course)
                if cid == db.DEFAULT_COURSE_ID:
                    st.html('<span class="desk-note">不可删除</span>')
                elif st.button("删除", key=f"delete_course_{cid}"):
                    confirm_delete(course)
