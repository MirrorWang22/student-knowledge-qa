"""学生端错题库：按课程回看收藏时的问答和引用。"""
from datetime import datetime
from html import escape
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from auth import require_role
from common import current_course_id
from modules import database as db
from student_ui import read_sources, render_answer, source_label, student_heading
from teacher_ui import table_header

student_id = require_role("student")["user_id"]
course_id = current_course_id()


def toggle_answer(fid):
    st.session_state.review_open = None if st.session_state.review_open == fid else fid


def remove_favorite(fid):
    db.delete_favorite(fid)
    if st.session_state.review_open == fid:
        st.session_state.review_open = None


def render_row(item):
    fid = item["fav_id"]
    opened = st.session_state.review_open == fid
    sources = read_sources(item["sources"])
    timestamp = datetime.fromtimestamp(item["created_at"]).strftime("%Y-%m-%d %H:%M")
    with st.container(key=f"review_line_{fid}" + ("_opened" if opened else "")):
        title, date, source, actions = st.columns(widths, gap=None, vertical_alignment="center")
        title.html(f'<div class="review-question">{escape(item["question"])}</div>')
        date.html(f'<span class="review-date">{timestamp}</span>')
        label = source_label(sources[0]) if sources else "暂无出处"
        source.html(f'<div class="review-source">{escape(label)}</div>')
        with actions.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.button("收起回答" if opened else "展开回答", key=f"review_toggle_{fid}",
                      icon=":material/expand_less:" if opened else ":material/expand_more:",
                      icon_position="right", on_click=toggle_answer, args=(fid,))
            st.button("删除", key=f"unfav_{fid}", icon=":material/delete:",
                      on_click=remove_favorite, args=(fid,))
    if opened:
        with st.container(key=f"review_answer_{fid}"):
            st.html('<strong class="review-answer-title">收藏时的回答</strong>')
            render_answer(item["answer"], sources)


student_heading("错题库", "在这里复习你从课程问答中收藏的问题，查看当时的回答和资料出处。")
courses = {c["course_id"]: c["name"] for c in db.list_courses()}
with st.container(key="review_toolbar", horizontal=True, vertical_alignment="center"):
    st.html('<span class="review-label">查看范围</span>', width="content")
    scope = st.segmented_control("查看范围", ["当前课程", "全部课程"], default="当前课程",
                                 required=True, label_visibility="collapsed", key="review_scope")
    show_all = scope == "全部课程"
    items = db.list_favorites(student_id, None if show_all else course_id)
    label = "全部课程" if show_all else courses.get(course_id, course_id)
    st.html(f'<div class="review-total">{escape(label)}　共收藏 <b>{len(items)}</b> 条</div>')

if not items:
    st.info("暂无收藏。在「课程问答」里点击「收藏到错题库」，就能在这里复习。")
    st.stop()

if "review_open" not in st.session_state:
    st.session_state.review_open = items[0]["fav_id"]

widths = [39, 17, 27, 17]
with st.container(key="review_table", gap=None):
    table_header("问题 收藏时间 资料出处 操作", widths)
    if show_all:
        grouped = {}
        for item in items:
            grouped.setdefault(item["course_id"], []).append(item)
        for cid, group in grouped.items():
            name = courses.get(cid, "已删除课程")
            st.html(f'<div class="review-group">{escape(name)}（{len(group)}）</div>')
            for item in group:
                render_row(item)
    else:
        for item in items:
            render_row(item)
