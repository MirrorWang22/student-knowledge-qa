# -*- coding: utf-8 -*-
"""登录页：身份 + 工号/学号 + 姓名，首次输入自动建档。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from auth import current_user, logout, ROLE_LABEL, render_login_modal

u = current_user()
if u:
    st.markdown("## 登录")
    st.success(f"已登录：**{u['name']}**（{ROLE_LABEL.get(u['role'], u['role'])} · {u['account']}）")
    st.caption("可从左侧选择对应身份的页面。")
    if st.button("退出登录", type="secondary"):
        logout()
        st.rerun()
    st.stop()

# ---- 登录弹窗（与主页共用同一实现）----
render_login_modal()
