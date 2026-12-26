"""学生端共用的桌面页头、回答与资料出处。"""
from html import escape
import json
from pathlib import Path

import streamlit as st
from teacher_ui import heading


def student_heading(title, description, *, clear=None):
    st.html(Path(__file__).with_name("student.css"))
    with st.container(key="student_header"):
        if clear is None:
            heading(title, description)
        else:
            left, right = st.columns([4, 1], vertical_alignment="center")
            with left:
                heading(title, description)
            with right.container(horizontal=True, horizontal_alignment="right"):
                st.button("清空对话", icon=":material/comments_disabled:", on_click=clear)


def read_sources(raw):
    """兼容历史收藏中为空或格式不完整的出处。"""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    return [s for s in raw if isinstance(s, dict)] if isinstance(raw, list) else []


def source_label(source):
    return " · ".join(filter(None, [source.get("doc_name") or "课程资料", source.get("locator")]))


def render_answer(content, sources, *, expanded=False):
    st.markdown(content)
    if not sources:
        return
    with st.expander(f"资料出处（{len(sources)} 条）", expanded=expanded):
        for source in sources:
            label = source_label(source)
            if source.get("heading"):
                label += " · " + source["heading"]
            snippet = escape(source.get("text") or "")
            quote = f"<blockquote>{snippet}</blockquote>" if snippet else ""
            st.html(f'<div class="student-cite"><span class="student-file"></span>'
                    f'{escape(label)}</div>{quote}')
