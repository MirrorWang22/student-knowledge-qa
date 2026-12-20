# -*- coding: utf-8 -*-
"""学生端：错题库 —— 收藏的好问题，按课程分类，可复习与删除"""
from __future__ import annotations

import sys
import json
from pathlib import Path
import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from auth import require_role
from common import current_course_id
from modules import database as db

_u = require_role("student")
_student_id = _u["user_id"]

st.markdown("## 我的错题库")
st.caption("在「课程问答」里点「收藏」的好问题都在这里，按课程分类，随时复习。")
st.divider()


def render_fav(f: dict, courses: dict):
    """渲染一条收藏卡片。"""
    ts = datetime.datetime.fromtimestamp(f["created_at"]).strftime("%m-%d %H:%M")
    with st.container(border=True):
        st.markdown(f"**❓ {f['question']}**")
        st.caption(f"收藏于 {ts}")
        with st.expander("查看当时的回答"):
            st.markdown(f["answer"])
            try:
                srcs = json.loads(f["sources"] or "[]")
            except Exception:
                srcs = []
            if srcs:
                st.caption("出处：")
                for s in srcs:
                    st.markdown(f"- {s.get('doc_name','')} · {s.get('locator','')} · {s.get('heading','') or '正文'}")
        if st.button("删除", key=f"unfav_{f['fav_id']}"):
            db.delete_favorite(f["fav_id"])
            st.success("已删除")
            st.rerun()


# 课程筛选：当前课程 / 全部课程
all_favs = db.list_favorites(_student_id)
_courses = {c["course_id"]: c["name"] for c in db.list_courses()}

filter_col, _ = st.columns([1, 3])
with filter_col:
    scope = st.selectbox("查看范围", ["当前课程", "全部课程"], index=0)

if scope == "当前课程":
    cid = current_course_id()
    favs = [f for f in all_favs if f["course_id"] == cid]
    label = _courses.get(cid, cid)
else:
    favs = all_favs
    label = "全部课程"

st.caption(f"共收藏 **{len(favs)}** 条 · {label}")
st.divider()

if not favs:
    st.info("这里还没有收藏。去「课程问答」提问，遇到值得记的问答点「收藏」吧。")
    st.stop()

if scope == "全部课程":
    grouped: dict[str, list] = {}
    for f in favs:
        grouped.setdefault(f["course_id"], []).append(f)
    for course_id, items in grouped.items():
        st.markdown(f"### {_courses.get(course_id, course_id)}（{len(items)}）")
        for f in items:
            render_fav(f, _courses)
        st.divider()
else:
    for f in favs:
        render_fav(f, _courses)
