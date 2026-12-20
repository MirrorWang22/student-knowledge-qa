# -*- coding: utf-8 -*-
"""教师端：高频问题看板 —— 核心差异化页面
只回答老师最关心的三个问题：学生在问什么？哪里卡住了？资料缺什么？
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
from common import current_course_id
from auth import require_role
from modules import database as db

require_role("teacher")

_course_id = current_course_id()
_course = db.get_course(_course_id)

st.markdown("## 学情看板")
if _course:
    st.markdown(f"当前课程：**{_course['name']}**" + (f" · {_course['term']}" if _course["term"] else ""))
st.caption("高频问题、薄弱知识点、资料缺口——帮你看清学生卡在哪里。")
st.divider()

_days_col, _ = st.columns([1, 4])
with _days_col:
    days = st.selectbox("时间范围", [7, 14, 30, 90], index=2)
stats = db.dashboard_stats(days=days, course_id=_course_id)

# ---- 四指标 ----
m1, m2, m3, m4 = st.columns(4)
m1.metric("提问总数", stats["total"])
m2.metric("活跃学生", stats["active_students"])
m3.metric("高频问题", stats["hot_count"])
m4.metric("资料缺口", stats["gap_count"], delta="需关注" if stats["gap_count"] else None, delta_color="off")

st.divider()

# ---- 高频问题 + 薄弱分布 ----
left, right = st.columns([1.4, 1])

with left:
    st.markdown("#### 高频问题 TOP 10")
    if not stats["hot"]:
        st.info("暂无提问数据")
    else:
        df = pd.DataFrame([
            {"问题": h["display"], "次数": h["count"], "出处": h.get("source", "")}
            for h in stats["hot"]
        ])
        st.bar_chart(df.set_index("问题")["次数"], horizontal=True, height=280)
        for i, h in enumerate(stats["hot"], 1):
            with st.expander(f"{i}. {h['display']}（{h['count']} 次）"):
                st.caption(f"出处：{h.get('source','无')}")
                st.markdown(f"> {h['sample']['answer'][:400]}")

with right:
    st.markdown("#### 知识点薄弱分布")
    if not stats["weak"]:
        st.info("暂无数据")
    else:
        wdf = pd.DataFrame(stats["weak"], columns=["知识点", "提问数"])
        st.bar_chart(wdf.set_index("知识点")["提问数"], height=280)
        st.caption("按提问涉及的知识块聚合，提问越多说明越需要重点讲评。")

st.divider()

# ---- 资料缺口（与高频问题分开呈现）----
st.markdown("#### 知识库缺口 · 学生问了但资料里没有")
st.caption("这部分问题当前资料无法回答——补上资料后，学生再问就能答对。")
if not stats["gaps"]:
    st.success("暂无缺口，资料覆盖良好")
else:
    for g in stats["gaps"]:
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{g['display']}**")
            c1.caption(f"被问 {g['count']} 次")
            if c2.button("标记已补资料", key=f"gap_{g['display'][:10]}"):
                st.success("已记录，补充资料后重新入库即可生效")

st.divider()

# ---- 最近提问 ----
st.markdown("#### 最近提问")
if stats["recent"]:
    rdf = pd.DataFrame([
        {
            "时间": st.session_state.get("tz", "") or __import__("datetime").datetime.fromtimestamp(r["ts"]).strftime("%m-%d %H:%M"),
            "问题": r["raw_query"][:40],
            "反馈": r["feedback"] or "未评价",
            "模式": "拒绝回答" if r["rejected"] else "正常回答",
        }
        for r in stats["recent"][:15]
    ])
    st.dataframe(rdf, use_container_width=True, hide_index=True)
else:
    st.info("暂无数据")
