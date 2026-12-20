# -*- coding: utf-8 -*-
"""Streamlit 共享：按课程隔离的向量库与问答引擎缓存、全局课程选择器。"""
from __future__ import annotations

import streamlit as st

from modules.store import VectorStore
from modules.engine import QAEgine
from modules import database as db


@st.cache_resource(show_spinner=False)
def get_store(course_id: str = "default") -> VectorStore:
    s = VectorStore(course_id)
    s.load()
    return s


@st.cache_resource(show_spinner=False)
def get_engine(course_id: str = "default") -> QAEgine:
    return QAEgine(get_store(course_id))


def reload_all(course_id: str = "default"):
    """某课程数据变更后清空其缓存重新加载。"""
    get_store.clear()
    get_engine.clear()


def reload_all_courses():
    """清空所有课程缓存（课程增删时使用）。"""
    get_store.clear()
    get_engine.clear()


def ensure_db():
    db.init_db()


def current_course_id() -> str:
    """当前选中课程的 id，默认课程兜底。"""
    cid = st.session_state.get("current_course_id", "default")
    # 校验课程是否还存在
    if db.get_course(cid) is None:
        cid = "default"
        st.session_state["current_course_id"] = cid
    return cid


def _sync_course_from_widget():
    """课程选择回调：把独立 widget 的值同步到 current_course_id。
    回调在 widget 实例化前运行，因此是 Streamlit 允许的赋值时机。"""
    st.session_state["current_course_id"] = st.session_state["_course_select"]


def course_selector() -> str:
    """侧边栏全局课程选择器，返回当前课程 id。"""
    courses = db.list_courses()
    if not courses:
        return "default"
    ids = [c["course_id"] for c in courses]
    labels = {c["course_id"]: f"{c['name']}（{c['term']}）" if c["term"] else c["name"]
              for c in courses}
    cur = current_course_id()
    if cur not in ids:
        cur = ids[0]
    idx = ids.index(cur)
    # 关键：selectbox 用独立 key "_course_select"，避免占用 current_course_id。
    # 否则课程管理页对 current_course_id 的直接赋值会抛
    # StreamlitWidgetAlreadyInstantiatedError。每次 rerun 用 index 把 widget
    # 显示同步回 current_course_id（支持页面里新建/切换/删除课程后刷新）。
    st.session_state["_course_select"] = ids[idx]
    selected = st.selectbox(
        "当前课程",
        ids,
        index=idx,
        format_func=lambda x: labels.get(x, x),
        key="_course_select",
        on_change=_sync_course_from_widget,
    )
    return selected


def page_header(title: str, desc: str):
    st.markdown(f"### {title}")
    st.caption(desc)
    st.divider()
