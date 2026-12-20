# -*- coding: utf-8 -*-
"""首页：未登录时内嵌登录框，登录后按身份展示引导。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from auth import current_user, render_login_form

u = current_user()

st.title("学生知识问答系统")
if not u:
    st.markdown("### 请先登录")
    st.caption("选择身份，输入工号/学号与姓名。首次登录自动建档，无需验证码。")
    render_login_form()
    st.stop()

if u["role"] == "teacher":
    st.markdown(f"欢迎，**{u['name']}** 老师。基于课程资料（RAG）的答疑 + 学情系统：")
    st.markdown("""
    - 在**课程管理**建课，每门课独立知识库
    - 在**上传建库**上传 PPT / Word / PDF，系统自动解析、切块、建库
    - 在**学情看板**看到学生高频问题与资料缺口，反向补资料
    """)
    st.divider()
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("**课程管理**\n创建与编辑课程，知识库按课程隔离")
    with c2:
        st.info("**上传建库**\n三格式解析，可预览并修正解析结果")
    with c3:
        st.info("**学情看板**\n高频问题、薄弱知识点、资料缺口")
else:
    st.markdown(f"欢迎，**{u['name']}** 同学。基于课程资料的智能答疑：")
    st.markdown("""
    - 在**课程问答**提问，得到**带出处**的引导式回答（不是直接给答案）
    - 回答帮到你了？点「收藏」存入**错题库**，随时复习
    - 检索不到会明确说"资料里没找到"，不会编造
    """)
    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.info("**课程问答**\n带出处回答、多轮追问、三态反馈")
    with c2:
        st.info("**错题库**\n收藏的好问题，按课程分类复习")
