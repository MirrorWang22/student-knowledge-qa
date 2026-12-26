"""课程管理、上传建库共用的桌面版标题和表头。"""
from html import escape
from pathlib import Path

import streamlit as st


def heading(title, description):
    st.html(Path(__file__).with_name("teacher.css"))
    st.html(f'<header class="desk-heading"><h1>{escape(title)}</h1>'
            f'<p>{escape(description)}</p></header>')


def panel_title(title, detail=""):
    st.html(f'<div class="desk-title">{escape(title)}<span>{escape(detail)}</span></div>')


def table_header(labels, widths):
    with st.container(key="table_heading"):
        for col, label in zip(st.columns(widths, gap=None), labels.split()):
            col.html(f'<span class="desk-th">{label}</span>')
