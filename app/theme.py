# -*- coding: utf-8 -*-
"""全局视觉样式：配色取自「某学校招生报到数据看板」模板，布局严格按产品原型。"""
from __future__ import annotations

from base64 import b64encode
from pathlib import Path

import streamlit as st

_LOGO = b64encode((Path(__file__).parent / "assets" / "favicon.svg").read_bytes()).decode("ascii")

_CSS = """
<style>
/* 页面标题和导航 */
:root {
    --board-blue: #277DD2;
    --board-ink: #1F4E79;
    --board-line: #C6DFF8;
    --board-tint: #EAF3FC;
}
[data-testid="stAppViewContainer"] {
    font-family: "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
}
[data-testid="stMainBlockContainer"] {
    padding: 1.5rem clamp(1rem, 3vw, 3.5rem) 4rem;
    max-width: 1680px;
}
[data-testid="stHeader"] { background: transparent; pointer-events: none; }
[data-testid="stHeader"] button { pointer-events: auto; }
[data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0.85rem; }
[data-testid="stMain"] :is(h1,h2,h3,h4) {
    font-family: inherit;
    color: var(--board-ink);
    font-weight: 600;
    padding: 0;
    margin-bottom: 0.7rem;
}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] :is(h1,h2) {
    background: var(--board-blue);
    color: white;
    border-radius: 10px;
    text-align: center;
    padding: 15px 20px;
    font-size: 1.45rem;
    line-height: 1.4;
}
[data-testid="stCaptionContainer"], .stCaption { color: #52677B !important; }
[data-testid="stMain"] h3 { font-size: 1.15rem; }
hr { border-color: #D5E3F2 !important; margin: 0.25rem 0 !important; }
[data-testid="stSidebar"] {
    width: 240px !important;
    min-width: min(240px, 90vw) !important;
    border-right: 1px solid #D5E3F2;
}
[data-testid="stSidebarHeader"] { padding: 0.5rem !important; min-height: 0; height: 36px; }
[data-testid="stSidebarUserContent"] { padding: 0 18px 1rem !important; }
.brand-block {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    color: var(--board-ink);
    font-size: 1rem;
    white-space: nowrap;
    font-weight: 700;
    padding: 12px 0 20px;
    margin-bottom: 10px;
    border-bottom: 1px solid #D5E3F2;
}
.brand-logo {
    width: 34px;
    flex-shrink: 0;
    height: 34px;
    background: url("data:image/svg+xml;base64,BOOK_ICON") center / contain no-repeat;
}
[data-testid="stSidebar"] :is(a, [data-testid="stPopoverButton"]) {
    border: 0;
    border-radius: 8px;
    color: #36546E;
    background: transparent;
    padding: 12px 16px;
    gap: 12px;
    justify-content: start;
}
[data-testid="stSidebar"] :is(a, [data-testid="stPopoverButton"]):hover {
    background: var(--board-tint);
    color: var(--board-ink);
}
[data-testid="stSidebar"] .st-key-active_page a {
    background: var(--board-blue);
    color: white;
}
[data-testid="stSidebar"] a :is(p,span) { color: inherit !important; }
@media (min-width: 769px) {
    [data-testid="stSidebarCollapseButton"] { display: none; }
    [data-testid="stSidebarHeader"] { display: none; }
    [data-testid="stSidebarUserContent"] { padding-top: 16px !important; }
}
@media (max-width: 768px) {
    [data-testid="stMainBlockContainer"] { padding-top: 3.5rem; }
}
[data-testid="stPopoverBody"] {
    background: #FFFFFF !important;
    border: 1px solid var(--board-line) !important;
    border-radius: 8px !important;
    box-shadow: 0 8px 28px rgba(39, 125, 210, 0.16) !important;
    padding: 8px !important;
    min-width: 156px !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button {
    display: block !important;
    width: 100% !important;
    text-align: left !important;
    border: none !important;
    background: transparent !important;
    color: #303133 !important;
    font-size: 0.88rem !important;
    padding: 9px 12px !important;
    border-radius: 5px !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:hover {
    background: #EAF4FE !important;
    color: var(--board-blue) !important;
}
.settings-user-card {
    padding: 10px 12px;
    font-size: 0.85rem;
    color: #303133;
    line-height: 1.7;
    border-bottom: 1px solid #EAF3FC;
    margin-bottom: 6px;
}
.settings-user-card .role { color: #617389; font-size: 0.78rem; }
/* ---------- 按钮与输入：模板蓝 var(--board-blue) / 细边浅蓝 ---------- */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
    border-radius: 6px !important;
    border: 1px solid var(--board-line) !important;
    background: #FFFFFF !important;
    color: var(--board-blue) !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
    padding: 0.4rem 0.9rem !important;
    transition: background-color .15s ease, border-color .15s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover {
    border-color: var(--board-blue) !important;
    background: #EAF4FE !important;
}
:is(.stButton, .stFormSubmitButton) > button[kind*="primary" i] {
    background: var(--board-blue) !important;
    border-color: var(--board-blue) !important;
    color: #FFFFFF !important;
}
:is(.stButton, .stFormSubmitButton) > button[kind*="primary" i]:hover {
    background: #1E6BB8 !important;
}
.stSelectbox > div > div, .stTextInput > div > div, .stTextArea > div > div {
    border-radius: 6px !important;
    border-color: var(--board-line) !important;
}
[data-testid="stMain"] .st-key-filters,
[data-testid="stMain"] [class*="st-key-course_card_"],
[data-testid="stMain"] [data-testid="stExpander"] details,
[data-testid="stMain"] [data-testid="stForm"] {
    background: white;
    border: 1px solid var(--board-line);
    border-radius: 10px;
}
[data-testid="stExpander"] summary { color: var(--board-ink); }
[data-testid="stMain"] [data-testid="stChatMessage"] {
    border: 1px solid var(--board-line);
    background: white;
}
[data-testid="stMain"] [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: var(--board-tint);
}

/* ---------- 学情分析页自定义组件（模板蓝底卡片 + 细边白面板） ---------- */
/* Markdown 默认的负下边距会让相邻卡片互相覆盖。 */
[data-testid="stMarkdownContainer"]:has(> :is(.panel, .kpi-card)) {
    display: flow-root;
    margin-bottom: 0 !important;
}
.panel {
    background: #FFFFFF;
    border: 1px solid var(--board-line);
    border-radius: 10px;
    padding: 14px 18px;
    overflow-x: auto;
}
.panel-title {
    font-size: 1.1rem;
    font-weight: 600;
    color: var(--board-ink);
    margin-bottom: 12px;
    padding-bottom: 8px;
    border-bottom: 1px solid #DCEBFA;
}
@media (max-width: 768px) {
    .panel { padding: 12px; }
    .panel svg { max-width: 46%; height: auto; }
    .doc-table { min-width: 580px; }
}
.kpi-card {
    background: var(--board-blue);
    border: 1px solid var(--board-blue);
    border-radius: 10px;
    padding: 18px 16px;
    text-align: center;
}
.kpi-label { font-size: 0.92rem; color: #FFFFFF; font-weight: 600; }
.kpi-value {
    font-size: 1.9rem;
    font-weight: 700;
    color: #FFFFFF;
    margin: 8px 0 6px;
    line-height: 1.2;
}
.kpi-desc { font-size: 0.85rem; color: #FFFFFF; }
.bar-row { margin-bottom: 11px; }
.bar-row:last-child { margin-bottom: 0; }
.bar-head {
    display: flex; justify-content: space-between;
    font-size: 0.88rem; color: #303133; margin-bottom: 4px;
}
.bar-head .val { color: var(--board-blue); font-weight: 600; white-space: nowrap; margin-left: 10px; }
.bar-track { background: #EAF3FC; border-radius: 4px; height: 12px; overflow: hidden; }
.bar-fill { background: var(--board-blue); height: 100%; border-radius: 4px; }
.bar-fill.alt { background: #D96F66; }
.panel .doc-table { margin-bottom: 0; width: 100%; border-collapse: collapse; font-size: 0.88rem; }
.doc-table th {
    text-align: left; font-weight: 600; color: var(--board-ink);
    padding: 9px 10px; border-bottom: 1px solid var(--board-line); background: #EAF4FE;
    white-space: nowrap;
}
.doc-table td {
    padding: 10px; border-bottom: 1px solid #EAF3FC; color: #303133; vertical-align: middle;
}
.doc-table tr:last-child td { border-bottom: none; }
.tag {
    display: inline-block; padding: 2px 8px; border-radius: 10px;
    font-size: 0.74rem; background: #E3F0FC; color: var(--board-blue); white-space: nowrap;
}
.tag.warn { background: #FCECEB; color: #AD443D; }
.empty-hint { text-align: center; color: #617389; font-size: 0.86rem; padding: 26px 0; }

/* 笔记本屏幕上给图表和表格留出更多首屏空间 */
@media (min-width: 1024px) and (max-height: 820px) {
    [data-testid="stMainBlockContainer"] { padding: 1rem 1.5rem 2rem; }
    [data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0.65rem; }
    [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] :is(h1,h2) {
        padding: 10px 16px;
        margin-bottom: 0.45rem;
    }
    [data-testid="stMain"] .st-key-filters { padding: 10px 14px; }
    .kpi-card { padding: 11px 12px; }
    .kpi-value { margin: 4px 0; }
    .panel { padding: 12px 16px; }
    .panel-title { margin-bottom: 8px; padding-bottom: 6px; }
    .bar-row { margin-bottom: 8px; }
    .doc-table :is(th,td) { padding: 7px 10px; }
}

/* 登录页 */
[data-testid="stAppViewContainer"]:has(.st-key-login_card) {
    background: linear-gradient(180deg, var(--board-blue) 0 34%, #F5F6F7 34%);
}
[data-testid="stMain"]:has(.st-key-login_card) [data-testid="stMainBlockContainer"] {
    margin: auto;
    padding: 24px 16px;
    max-width: 468px;
}
.st-key-login_card {
    background: white;
    border: 1px solid var(--board-line);
    border-radius: 14px;
    box-shadow: 0 12px 36px rgba(31,78,121,.14);
    padding: clamp(20px, 5vw, 36px);
}
.st-key-login_card .brand-block {
    justify-content: flex-start;
    padding-top: 0;
    font-size: 1.35rem;
}
.st-key-login_card [data-testid="stForm"] {
    border: 0 !important;
    padding: 0 !important;
}
.st-key-login_card [data-testid="stRadio"] [role="radiogroup"] { gap: 2rem; }
.st-key-login_card [data-testid="stFormSubmitButton"] button {
    min-height: 44px;
    background: var(--board-blue) !important;
    color: white !important;
}
.st-key-login_card [data-testid="stFormSubmitButton"] button:hover { background: #1E6BB8 !important; }
.login-modal-title {
    color: var(--board-ink);
    font-size: 1.15rem;
    margin: 18px 0 10px;
    font-weight: 600;
}

/* ---------- 隐藏右上角 Deploy 与顶栏菜单 ---------- */
.stAppDeployButton, [data-testid="stAppDeployButton"], .stDeployButton {
    display: none !important;
}
[data-testid="stMainMenu"] { display: none !important; }
</style>
"""


def apply_theme():
    st.html(_CSS.replace("BOOK_ICON", _LOGO))
