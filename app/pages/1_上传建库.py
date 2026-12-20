# -*- coding: utf-8 -*-
"""教师端：上传资料 -> 解析预览修正 -> 入库"""
from __future__ import annotations

import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import streamlit as st
from common import get_store, get_engine, reload_all, current_course_id
from auth import require_role
from modules import parser, chunker, database as db
from config import UPLOAD_DIR, effective_mode

require_role("teacher")

# 一次性提示：入库/删除成功后再 rerun 仍能显示（st.success 紧跟 rerun 会丢失）
if st.session_state.get("_flash"):
    st.success(st.session_state.pop("_flash"))

_course_id = current_course_id()
_course = db.get_course(_course_id)

st.markdown("## 上传建库")
if _course:
    st.markdown(f"当前课程：**{_course['name']}**" + (f" · {_course['term']}" if _course["term"] else ""))
st.caption("上传教学资料 → 预览并修正解析结果 → 确认入库。解析质量直接决定回答质量，请务必过一遍预览。")
st.divider()

# ---- 上传区 ----
col_up, col_list = st.columns([1.1, 1])

with col_up:
    st.markdown("#### 上传资料")
    uploaded = st.file_uploader(
        "拖拽文件到此处，或点击选择",
        type=["pptx", "ppt", "docx", "doc", "pdf"],
        help="支持 PPTX / DOCX / PDF，单个文件 ≤ 50MB。老版 .ppt / .doc 请先另存为 .pptx / .docx",
    )
    if uploaded is not None:
        ext = Path(uploaded.name).suffix.lower()
        # 老版 Office 二进制格式（.ppt/.doc）python-pptx / python-docx 均无法解析，
        # 给出明确中文引导，而不是让控件抛生硬的英文 MIME 报错。
        if ext in (".ppt", ".doc"):
            new_ext = ".pptx" if ext == ".ppt" else ".docx"
            st.error(
                f"暂不支持老版 **{ext}** 格式。请用 PowerPoint / Word 打开该文件，"
                f"选择「另存为」→ 保存类型选 **{new_ext}**，再重新上传。"
            )
            st.caption("例如：3-分布式文件系统HDFS.ppt → 3-分布式文件系统HDFS.pptx")
        elif uploaded.size > 50 * 1024 * 1024:
            st.error("文件超过 50MB，请压缩后再上传")
        else:
            st.success(f"已选择：{uploaded.name}（{uploaded.size/1024:.0f} KB）")
            if st.button("解析并预览", type="primary", use_container_width=True):
                with st.spinner("正在解析..."):
                    tmp = UPLOAD_DIR / uploaded.name
                    tmp.write_bytes(uploaded.getbuffer())
                    units = parser.parse_document(tmp)
                    doc_id = uuid.uuid4().hex[:12]
                    chunks = chunker.build_chunks(units, doc_id, uploaded.name)
                    st.session_state["pending"] = {
                        "doc_id": doc_id, "name": uploaded.name,
                        "type": Path(uploaded.name).suffix.lower(),
                        "chunks": chunks, "size_kb": uploaded.size / 1024,
                        "path": str(tmp), "course_id": _course_id,
                    }
                st.rerun()

with col_list:
    st.markdown("#### 已入库资料")
    docs = db.list_documents(_course_id)
    if not docs:
        st.info("这门课还没有资料，先在左侧上传一份吧。")
    else:
        for d in docs:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"**{d['doc_name']}**")
                c1.caption(f"{d['file_type']} · {d['chunk_count']} 块 · {d['size_kb']:.0f} KB")
                if c2.button("删除", key=f"del_{d['doc_id']}", type="secondary"):
                    store = get_store(_course_id)
                    store.delete_document(d["doc_id"])
                    db.delete_document(d["doc_id"])
                    reload_all(_course_id)
                    st.success("已删除")
                    st.rerun()

# ---- 解析预览与修正（关键卡点）----
st.divider()
if "pending" in st.session_state:
    p = st.session_state["pending"]
    # 若解析后切换了课程，提示并阻止误入库
    if p.get("course_id") != _course_id:
        st.warning("这份待入库资料属于另一门课程，请切回对应课程后再入库，或取消重新上传。")
        if st.button("取消本次解析", type="secondary"):
            st.session_state.pop("pending", None)
            st.session_state.pop("deleted_idx", None)
            st.session_state.pop("reveal_chunks", None)
            st.rerun()
        st.stop()

    chunks = p["chunks"]
    edit_key = f"edited_{p['doc_id']}"
    if edit_key not in st.session_state:
        st.session_state[edit_key] = [dict(c) for c in chunks]
    to_delete = set(st.session_state.get("deleted_idx", set()))
    noise_count = sum(1 for c in chunks if c["heading"] == "" and len(c["text"]) < 40)

    def _do_ingest():
        """把当前编辑后的块正式入库。"""
        final = [c for i, c in enumerate(st.session_state[edit_key])
                 if i not in set(st.session_state.get("deleted_idx", set()))]
        if not final:
            st.error("没有可入库的块，请检查解析结果")
            return
        store = get_store(_course_id)
        store.add_document(final)
        db.save_document(p["doc_id"], p["name"], p["type"], len(final), p["size_kb"], _course_id)
        reload_all(_course_id)
        get_engine(_course_id).refresh()
        st.session_state.pop("pending", None)
        st.session_state.pop("deleted_idx", None)
        st.session_state.pop("reveal_chunks", None)
        st.session_state.pop(edit_key, None)
        st.session_state["_flash"] = f"入库成功：{len(final)} 块。现在可以去「课程问答」提问了。"
        st.rerun()

    # 默认只展示解析摘要，不把上百个块一次性铺开
    if not st.session_state.get("reveal_chunks", False):
        st.markdown(f"#### 解析完成：{p['name']}")
        with st.container(border=True):
            st.markdown(f"**共切出 {len(chunks)} 块**")
            meta = [f"{p['size_kb']:.0f} KB"]
            if noise_count:
                meta.append(f"其中 {noise_count} 块疑似噪声（可查看后删除）")
            st.caption(" · ".join(meta))
            st.caption("大文件通常会有上百块，建议先查看分块、删掉噪声块再入库，回答质量更高。")
            st.divider()
            b1, b2, b3 = st.columns([1, 1, 1])
            if b1.button("确认入库", type="primary", use_container_width=True):
                _do_ingest()
            if b2.button("查看分块", use_container_width=True):
                st.session_state["reveal_chunks"] = True
                st.rerun()
            if b3.button("取消本次解析", use_container_width=True):
                st.session_state.pop("pending", None)
                st.session_state.pop("deleted_idx", None)
                st.session_state.pop("reveal_chunks", None)
                st.rerun()
    else:
        # 老师主动要求查看：才展开分块列表，可编辑/删除
        st.markdown(f"#### 解析预览：{p['name']}")
        st.caption(f"共切出 {len(chunks)} 块（已删除 {len(to_delete)} 块）。可逐块编辑内容或删除噪声块。")
        if st.button("收起分块列表", type="secondary"):
            st.session_state["reveal_chunks"] = False
            st.rerun()
        st.divider()

        edited = st.session_state[edit_key]
        for i, c in enumerate(edited):
            if i in to_delete:
                continue
            is_noise = c["heading"] == "" and len(c["text"]) < 40
            with st.expander(
                f"块 {i+1} · {c['locator']} · {c['knowledge_tag']}" + (" · 疑似噪声" if is_noise else ""),
                expanded=False,
            ):
                st.caption(f"标题：{c['heading'] or '（无）'}")
                new_text = st.text_area("内容", c["text"], height=130, key=f"ta_{p['doc_id']}_{i}")
                st.session_state[edit_key][i]["text"] = new_text
                c1, c2 = st.columns(2)
                if c1.button("删除此块", key=f"rm_{p['doc_id']}_{i}"):
                    to_delete.add(i)
                    st.session_state["deleted_idx"] = to_delete
                    st.rerun()
                st.caption(f"出处：{c['doc_name']} {c['locator']}")

        st.divider()
        if st.button("✓ 确认入库", type="primary"):
            _do_ingest()
