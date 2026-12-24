# -*- coding: utf-8 -*-
"""教师端：课程管理 —— 创建/编辑/删除课程，知识库按课程隔离"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from common import reload_all_courses, current_course_id
from auth import require_role
from modules import database as db
from config import course_vector_dir

require_role("teacher")

st.markdown("## 课程管理")
st.caption("一门课程一个独立知识库——资料、问答记录、学情看板互不干扰。在这里创建和管理课程。")
st.divider()

courses = db.list_courses()

# ---- 新建课程 ----
with st.expander("新建课程", expanded=False):
    with st.form("new_course_form", clear_on_submit=True):
        nc1, nc2 = st.columns([2, 1])
        name = nc1.text_input("课程名称", placeholder="例如：数据结构与算法")
        term = nc2.text_input("学期", placeholder="例如：2026秋")
        color = st.color_picker("标识色", db.COURSE_COLORS[len(courses) % len(db.COURSE_COLORS)])
        submitted = st.form_submit_button("创建课程", type="primary", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("请填写课程名称")
            else:
                cid = db.create_course(name.strip(), term.strip(), color)
                st.session_state["current_course_id"] = cid
                reload_all_courses()
                st.success(f"课程「{name.strip()}」已创建。现在去「上传建库」添加资料吧。")
                st.rerun()

st.divider()

# ---- 课程列表 ----
st.markdown(f"#### 我的课程（{len(courses)}）")
if not courses:
    st.info("还没有课程，点上方「新建课程」创建第一门课。")
else:
    for c in courses:
        is_default = c["course_id"] == db.DEFAULT_COURSE_ID
        is_current = c["course_id"] == current_course_id()
        doc_count = db.course_doc_count(c["course_id"])
        with st.container(border=True, key=f"course_card_{c['course_id']}"):
            bar, body = st.columns([0.02, 1])
            bar.markdown(
                f"<div style='background:{c['color']};height:64px;border-radius:4px'></div>",
                unsafe_allow_html=True,
            )
            with body:
                title = f"**{c['name']}**"
                if is_current:
                    title += " · `当前`"
                st.markdown(title)
                meta = []
                if c["term"]:
                    meta.append(c["term"])
                meta.append(f"{doc_count} 份资料")
                if is_default:
                    meta.append("系统默认")
                st.caption(" · ".join(meta))

                bc1, bc2, bc3 = st.columns([1, 1, 2])
                if bc1.button("切换为此课程", key=f"sw_{c['course_id']}",
                              use_container_width=True, disabled=is_current):
                    st.session_state["current_course_id"] = c["course_id"]
                    st.success(f"已切换到「{c['name']}」")
                    st.rerun()

                with bc2.popover("编辑", use_container_width=True):
                    with st.form(f"edit_{c['course_id']}"):
                        e_name = st.text_input("课程名称", c["name"])
                        e_term = st.text_input("学期", c["term"])
                        e_color = st.color_picker("标识色", c["color"])
                        if st.form_submit_button("保存", type="primary"):
                            db.update_course(c["course_id"], e_name.strip(), e_term.strip(), e_color)
                            reload_all_courses()
                            st.success("已保存")
                            st.rerun()

                if not is_default:
                    if bc3.button("删除课程", key=f"del_{c['course_id']}", type="secondary"):
                        st.session_state["confirm_del"] = c["course_id"]
                        st.rerun()

# ---- 删除确认（危险操作二次确认）----
if "confirm_del" in st.session_state:
    cid = st.session_state["confirm_del"]
    target = db.get_course(cid)
    if target:
        st.divider()
        st.warning(f"确认删除课程「{target['name']}」？该课程的所有资料、问答记录和向量索引都会被删除，且不可恢复。")
        dc1, dc2 = st.columns([1, 4])
        if dc1.button("确认删除", type="primary"):
            import shutil
            db.delete_course(cid)
            vdir = course_vector_dir(cid)
            if vdir.exists():
                shutil.rmtree(vdir, ignore_errors=True)
            if current_course_id() == cid:
                st.session_state["current_course_id"] = "default"
            st.session_state.pop("confirm_del", None)
            reload_all_courses()
            st.success(f"课程「{target['name']}」已删除")
            st.rerun()
        if dc2.button("取消", type="secondary"):
            st.session_state.pop("confirm_del", None)
            st.rerun()
