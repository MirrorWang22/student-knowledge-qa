# -*- coding: utf-8 -*-
"""教师端：学情分析 —— 基于学生提问与 RAG 知识库命中情况复盘。
布局对齐产品原型：筛选条 / 三指标卡 / 高频提问 TOP10 / 薄弱知识点分布 / 资料缺口清单。
"""
from __future__ import annotations

import html
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd

from common import current_course_id
from auth import require_role
from modules import database as db
from teacher_ui import heading

require_role("teacher")

RANGE_DAYS = {"本周": 7, "近两周": 14, "近30天": 30, "近90天": 90}
DONUT_COLORS = ["#277DD2", "#D96F66", "#00CED1", "#E2BD84",
                "#7A90E0", "#3BA272", "#2BE7FF", "#0A8ADA"]

# ---------- 标题 ----------
heading("学情分析", "基于学生提问与 RAG 知识库命中情况，复盘高频问题、薄弱知识点与资料缺口")

# ---------- 筛选条 ----------
courses = db.list_courses()
course_ids = [c["course_id"] for c in courses]
course_labels = {
    c["course_id"]: (f"{c['name']}（{c['term']}）" if c["term"] else c["name"])
    for c in courses
}
cur = current_course_id()
if cur not in course_ids:
    cur = course_ids[0] if course_ids else "default"
    st.session_state["current_course_id"] = cur

with st.container(border=True, key="filters"):
    f1, f2, f3, f4 = st.columns([1.7, 1.1, 0.8, 0.8], vertical_alignment="bottom")
    selected_course = f1.selectbox(
        "课程分类", course_ids, index=course_ids.index(cur),
        format_func=lambda x: course_labels.get(x, x),
    )
    range_label = f2.selectbox("时间范围", list(RANGE_DAYS.keys()), index=0)

    _course_id = selected_course
    _course = db.get_course(_course_id)
    stats = db.dashboard_stats(days=RANGE_DAYS[range_label], course_id=_course_id)

    export_rows = []
    for h in stats["hot"]:
        export_rows.append({"类别": "高频提问", "问题 / 知识点": h["display"],
                            "次数": h["count"], "出处": h.get("source", ""), "时间": ""})
    for name, cnt in stats["weak"]:
        export_rows.append({"类别": "薄弱知识点", "问题 / 知识点": name,
                            "次数": cnt, "出处": "", "时间": ""})
    for g in stats["gaps"]:
        export_rows.append({"类别": "资料缺口", "问题 / 知识点": g["display"],
                            "次数": g["count"], "出处": "",
                            "时间": datetime.fromtimestamp(g["ts"]).strftime("%Y-%m-%d %H:%M")})
    _csv_bytes = pd.DataFrame(export_rows,
                              columns=["类别", "问题 / 知识点", "次数", "出处", "时间"]) \
        .to_csv(index=False).encode("utf-8-sig")

    with f3:
        if st.button("刷新数据", type="primary", use_container_width=True):
            st.rerun()
    with f4:
        st.download_button(
            "导出报表", data=_csv_bytes,
            file_name=f"学情分析_{_course['name'] if _course else '课程'}_{datetime.now():%Y%m%d}.csv",
            mime="text/csv", use_container_width=True,
        )

if selected_course != current_course_id():
    st.session_state["current_course_id"] = selected_course
    st.rerun()

# ---------- 三指标卡 ----------
total = stats["total"]
gap_count = stats["gap_count"]
recall = (total - gap_count) / total * 100 if total else 0.0

m1, m2, m3 = st.columns(3)
for col, label, value, desc in [
    (m1, "总提问次数", str(total), "所选时段内全部学生提问"),
    (m2, "有效召回率", f"{recall:.1f}%" if total else "—", "知识库命中 · 命中率"),
    (m3, "资料缺口数", str(gap_count), "RAG 检索无匹配来源，需补充材料"),
]:
    col.markdown(
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-desc">{desc}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )



# ---------- 高频提问 TOP10 + 薄弱知识点分布 ----------
left, right = st.columns([1.45, 1])

with left:
    if not stats["hot"]:
        body = '<div class="empty-hint">所选时段暂无提问数据</div>'
    else:
        max_cnt = max(h["count"] for h in stats["hot"])
        bars = []
        for i, h in enumerate(stats["hot"]):
            q = html.escape(h["display"])
            if len(q) > 40:
                q = q[:40] + "…"
            pct = h["count"] / max_cnt * 100
            fill_cls = "bar-fill" if i % 2 == 0 else "bar-fill alt"
            bars.append(
                f'<div class="bar-row">'
                f'<div class="bar-head"><span>{i+1}. {q}</span>'
                f'<span class="val">{h["count"]} 次</span></div>'
                f'<div class="bar-track"><div class="{fill_cls}" style="width:{pct:.1f}%"></div></div>'
                f'</div>'
            )
        body = "".join(bars)
    st.markdown(
        f'<div class="panel"><div class="panel-title">高频提问 TOP10</div>{body}</div>',
        unsafe_allow_html=True,
    )

with right:
    if not stats["weak"]:
        body = '<div class="empty-hint">暂无知识点分布数据</div>'
    else:
        weak_total = sum(v for _, v in stats["weak"])
        r, cx, cy, sw = 52, 72, 72, 20
        circ = 2 * math.pi * r
        offset = 0.0
        segs = []
        legends = []
        for i, (name, val) in enumerate(stats["weak"]):
            color = DONUT_COLORS[i % len(DONUT_COLORS)]
            dash = val / weak_total * circ
            segs.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
                f'stroke-width="{sw}" stroke-dasharray="{dash:.2f} {circ-dash:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"/>'
            )
            n = html.escape(name)
            if len(n) > 16:
                n = n[:16] + "…"
            legends.append(
                f'<div style="display:flex;align-items:center;gap:8px;font-size:0.78rem;'
                f'color:#303133;margin-bottom:6px">'
                f'<span style="width:9px;height:9px;border-radius:2px;background:{color};'
                f'display:inline-block;flex-shrink:0"></span>'
                f'<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{n}</span>'
                f'<span style="color:#277DD2;font-weight:600">{val}</span></div>'
            )
            offset += dash
        body = (
            '<div style="display:flex;align-items:center;gap:16px">'
            f'<svg width="144" height="144" viewBox="0 0 144 144" style="flex-shrink:0;max-width:48%">'
            f'{"".join(segs)}'
            f'<text x="72" y="70" text-anchor="middle" font-size="21" font-weight="600" '
            f'fill="#277DD2">{weak_total}</text>'
            f'<text x="72" y="88" text-anchor="middle" font-size="10" fill="#909399">提问数</text>'
            f'</svg>'
            f'<div style="flex:1;min-width:0">{"".join(legends)}</div>'
            f'</div>'
        )
    st.markdown(
        f'<div class="panel"><div class="panel-title">薄弱知识点分布</div>{body}</div>',
        unsafe_allow_html=True,
    )

# ---------- 资料缺口清单 ----------
if not stats["gaps"]:
    rows_html = '<tr><td colspan="5" class="empty-hint">暂无资料缺口，当前资料覆盖良好</td></tr>'
else:
    gap_rows = []
    for g in stats["gaps"]:
        is_hot_gap = g["count"] >= 2
        cls = "tag warn" if is_hot_gap else "tag"
        status = "高频缺口" if is_hot_gap else "待补充"
        gap_rows.append(
            f'<tr>'
            f'<td>{html.escape(g["display"][:56])}</td>'
            f'<td>{datetime.fromtimestamp(g["ts"]).strftime("%Y-%m-%d %H:%M")}</td>'
            f'<td>待补充</td>'
            f'<td><span class="{cls}">{status}</span></td>'
            f'<td></td>'
            f'</tr>'
        )
    rows_html = "".join(gap_rows)

st.markdown(
    f'<div class="panel"><div class="panel-title">资料缺口清单</div>'
    f'<table class="doc-table"><thead><tr>'
    f'<th>问题摘要</th><th>提问时间</th><th>预估归属章节</th><th>状态</th><th>操作</th>'
    f'</tr></thead><tbody>{rows_html}</tbody></table></div>',
    unsafe_allow_html=True,
)
