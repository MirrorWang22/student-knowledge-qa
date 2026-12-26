# -*- coding: utf-8 -*-
"""学生端：提问 -> 带出处回答 -> 三态反馈 -> 多轮追问"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from common import get_store, get_engine, current_course_id
from auth import require_role
from modules import database as db
from student_ui import render_answer, student_heading

_student_id = require_role("student")["user_id"]

_course_id = current_course_id()


def clear_chat():
    st.session_state.messages = []
    st.session_state.last_log_id = None
    st.session_state.pending_query = None


def feedback(message, choice):
    db.set_feedback(message["log_id"], choice)
    message["feedback_done"] = True


def render_actions(message, latest, saved):
    log_id = message["log_id"]
    with st.container(key=f"qa_actions_{log_id}", horizontal=True,
                      vertical_alignment="center", horizontal_alignment="right"):
        if latest and not message.get("feedback_done"):
            st.html('<span class="feedback-label">这条回答帮到你了吗？</span>', width="content")
            for choice, icon in (("有帮助", ":material/thumb_up:"),
                                 ("没帮助", ":material/thumb_down:"), ("资料里没有", None)):
                st.button(choice, key=f"feedback_{log_id}_{choice}", icon=icon,
                          on_click=feedback, args=(message, choice))
        elif message.get("feedback_done"):
            st.html('<span class="feedback-label">感谢反馈</span>', width="content")
        if message.get("question"):
            collected = message["question"] in saved
            st.button("已收藏到错题库" if collected else "收藏到错题库",
                      icon=":material/bookmark_added:" if collected else ":material/bookmark_border:",
                      key=f"fav_{log_id}", disabled=collected, on_click=db.add_favorite,
                      args=(_student_id, _course_id, message["question"], message["content"],
                            message.get("sources", [])))


def render_message(message, latest, saved):
    if message["role"] == "user":
        st.html(f'<div class="student-question"><span>{escape(message["content"])}</span>'
                '<i aria-hidden="true"></i></div>')
        return
    st.html('<div class="student-assistant"><span class="brand-logo"></span>课程问答助手</div>')
    with st.container(key=f"qa_answer_{message['log_id']}"):
        render_answer(message["content"], message.get("sources", []), expanded=latest)
        render_actions(message, latest, saved)


if st.session_state.get("chat_course_id") != _course_id or "messages" not in st.session_state:
    clear_chat()
    st.session_state.chat_course_id = _course_id

student_heading("课程问答", "回答依据当前课程的教学资料生成。展开出处，可以核对原文。", clear=clear_chat)
store = get_store(_course_id)
if not store.chunks:
    st.info("这门课还没有教学资料。请切换课程，或请老师先上传资料。")
    st.stop()

engine = get_engine(_course_id)
messages = st.session_state.messages
# Streamlit 用固定高度启用原生滚动；桌面样式让历史区占满页头和输入框之间的空间。
with st.container(key="qa_conversation", height=620, border=True, autoscroll=True):
    if messages:
        saved = {f["question"] for f in db.list_favorites(_student_id, _course_id)}
        for idx, message in enumerate(messages):
            render_message(message, idx == len(messages) - 1, saved)
    else:
        with st.container(key="qa_examples"):
            st.html('<div class="student-assistant"><span class="brand-logo"></span>课程问答助手</div>')
            st.markdown("你想了解这门课的哪些内容？可以直接输入问题，也可以试试下面的提问。")
            quick = ["这门课主要讲什么？", "什么是树的遍历？", "快速排序的复杂度是多少？"]
            for col, question in zip(st.columns(len(quick)), quick):
                if col.button(question, width="stretch"):
                    st.session_state.pending_query = question

with st.container(key="qa_composer"):
    query = st.chat_input("输入你的问题…", key=f"ask_{_course_id}")
    st.html('<span class="send-hint">按 Enter 发送，Shift + Enter 换行</span>')

active_query = (query or st.session_state.pending_query or "").strip()
if active_query:
    st.session_state.pending_query = None
    query = active_query

    history = [
        {"query": messages[i]["content"],
         "answer": messages[i+1]["content"]}
        for i in range(0, len(messages), 2)
    ]

    with st.spinner("正在检索课程资料并作答…"):
        result = engine.answer(query, history)

    # 写日志：用当前登录学生的 user_id 作匿名标识（随机串，不含姓名学号），
    # 这样看板能正确区分不同学生，活跃学生数才准确。多用户并发时各自记各自的。
    log_id = db.log_qa(
        raw_query=query,
        rewritten=result.rewrite,
        answer=result.answer,
        sources=result.sources,
        scores=result.scores,
        rejected=result.rejected,
        mode=result.mode,
        course_id=_course_id,
        student_anon=_student_id,
    )
    st.session_state.last_log_id = log_id

    msg = {
        "role": "assistant",
        "content": result.answer,
        "sources": result.sources,
        "rejected": result.rejected,
        "log_id": log_id,
        "question": query,
        "feedback_done": False,
    }
    messages.extend([{"role": "user", "content": query}, msg])
    st.rerun()
