# -*- coding: utf-8 -*-
"""学生端：提问 -> 带出处回答 -> 三态反馈 -> 多轮追问"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from common import get_store, get_engine, current_course_id
from auth import require_role
from modules import database as db

_u = require_role("student")
_student_id = _u["user_id"]

_course_id = current_course_id()
_course = db.get_course(_course_id)

st.markdown("## 课程问答")
if _course:
    st.markdown(f"当前课程：**{_course['name']}**" + (f" · {_course['term']}" if _course["term"] else ""))
st.caption("基于老师上传的资料回答。回答会标注出处，并尽量给你思路而不是直接答案。")
st.divider()

# 切换课程时清空对话，避免跨课程上下文串味
if st.session_state.get("chat_course_id") != _course_id:
    st.session_state["messages"] = []
    st.session_state["last_log_id"] = None
    st.session_state["chat_course_id"] = _course_id

engine = get_engine(_course_id)
store = get_store(_course_id)

if not store.chunks:
    st.warning("这门课的知识库还是空的。请先让老师在「上传建库」为该课上传资料。")
    st.stop()

# ---- 初始化对话 ----
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_log_id" not in st.session_state:
    st.session_state.last_log_id = None

# 显示历史
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            st.markdown(m["content"])
        else:
            st.markdown(m["content"])
            if m.get("sources"):
                with st.expander(f"出处（{len(m['sources'])} 条）"):
                    for s in m["sources"]:
                        st.markdown(f"- **{s['doc_name']}** · {s['locator']} · {s['heading'] or '正文'}")
                        st.caption(s["text"][:160] + "…")
            # 收藏到错题库（学生）
            fav_col, _ = st.columns([1, 3])
            if m.get("favorited"):
                fav_col.caption("已收藏到错题库")
            elif m.get("question"):
                if fav_col.button("收藏", key=f"fav_{m.get('log_id')}"):
                    db.add_favorite(
                        _student_id, _course_id,
                        m["question"], m["content"], m.get("sources", []),
                    )
                    m["favorited"] = True
                    st.success("已收藏到错题库")
                    st.rerun()
            if m.get("feedback_done"):
                st.caption("✓ 感谢反馈")

# ---- 快捷提问 ----
# 快捷按钮不直接回答，而是把问题暂存为 pending，交给下方统一入口处理，
# 避免"问题发出去了却没人回答"的假死现象。
if "pending_query" not in st.session_state:
    st.session_state.pending_query = None

if not st.session_state.messages:
    st.markdown("**试试问：**")
    quick = ["这门课主要讲什么？", "什么是树的遍历？", "快速排序的复杂度是多少？"]
    qs = st.columns(len(quick))
    for i, q in enumerate(quick):
        if qs[i].button(q, use_container_width=True):
            st.session_state.pending_query = q
            st.rerun()

# ---- 输入框 ----
query = st.chat_input("输入你的问题…")
# 输入框优先；否则取快捷按钮暂存的问题
if query:
    st.session_state.pending_query = None
    active_query = query
else:
    active_query = st.session_state.pending_query

if active_query:
    st.session_state.pending_query = None
    query = active_query
    st.session_state.messages.append({"role": "user", "content": query})

    history = [
        {"query": st.session_state.messages[i]["content"],
         "answer": st.session_state.messages[i+1]["content"]}
        for i in range(0, len(st.session_state.messages) - 1, 2)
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
        "favorited": False,
        "feedback_done": False,
    }
    st.session_state.messages.append(msg)
    st.rerun()

# ---- 反馈区（针对最后一条回答）----
last = st.session_state.messages[-1] if st.session_state.messages else None
if last and last["role"] == "assistant" and not last.get("feedback_done"):
    st.divider()
    st.markdown("**这条回答帮到你了吗？**（你的反馈会帮助老师改进课程资料和回答质量）")
    fb = st.columns([1, 1, 1, 3])
    if fb[0].button("有帮助", use_container_width=True):
        db.set_feedback(last["log_id"], "有帮助")
        st.session_state.messages[-1]["feedback_done"] = True
        st.rerun()
    if fb[1].button("没帮助", use_container_width=True):
        db.set_feedback(last["log_id"], "没帮助")
        st.session_state.messages[-1]["feedback_done"] = True
        st.rerun()
    if fb[2].button("资料里没有", use_container_width=True):
        db.set_feedback(last["log_id"], "资料里没有")
        st.session_state.messages[-1]["feedback_done"] = True
        st.rerun()

# ---- 侧边控制 ----
with st.sidebar:
    st.divider()
    if st.button("🧹 清空对话"):
        st.session_state.messages = []
        st.session_state.last_log_id = None
        st.session_state.pending_query = None
        st.rerun()
    st.caption(f"知识库：{len(store.chunks)} 块")
