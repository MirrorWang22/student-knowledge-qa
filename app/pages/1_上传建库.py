"""教师上传建库：文件解析、分块校对、确认入库和资料管理。"""
from datetime import datetime
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

import streamlit as st

from auth import require_role
from common import current_course_id, get_engine, get_store, reload_all
from config import UPLOAD_DIR
from modules import chunker, database as db, parser
from teacher_ui import heading, panel_title, table_header

require_role("teacher")
cid = current_course_id()
course = db.get_course(cid)
# 保存当前会话各课程的草稿。切换课程、折叠分块时不丢失已编辑的内容。
workspace = st.session_state.setdefault("course_uploads", {}).setdefault(
    cid, {"drafts": {}, "active": None, "expanded": False}
)
drafts = workspace["drafts"]


def file_size(kb):
    return f"{kb / 1024:.1f} MB" if kb >= 1024 else f"{kb:.0f} KB"


def parse_file(draft):
    suffix = draft["file_type"]
    if suffix in (".ppt", ".doc"):
        draft["error"] = f"请将 {suffix} 文件另存为 {suffix}x 格式后重新上传。"
        return
    if suffix not in parser.PARSERS:
        draft["error"] = "请上传 PPTX、DOCX 或 PDF 格式的资料。"
        return
    if draft["size_kb"] > 50 * 1024:
        draft["error"] = "单个文件不能超过 50 MB，请压缩后再上传。"
        return
    draft.pop("error", None)
    with st.spinner(f"正在解析 {draft['doc_name']}…"):
        try:
            # 每次解析使用独立目录，避免同名上传互相覆盖。
            with TemporaryDirectory(dir=UPLOAD_DIR) as directory:
                path = Path(directory) / ("source" + suffix)
                path.write_bytes(draft["data"])
                units = parser.parse_document(path)
                chunks = chunker.build_chunks(units, draft["doc_id"], draft["doc_name"])
        except Exception as exc:
            draft["error"] = f"解析失败，请检查文件是否损坏或加密。{exc}"
            return
    if not chunks:
        draft["error"] = "未提取到正文。扫描件请先识别文字，再重新上传。"
        return
    draft.pop("data", None)
    draft["chunks"] = chunks


def select_draft(doc_id):
    workspace["active"] = doc_id
    workspace["expanded"] = False


def discard(doc_id):
    drafts.pop(doc_id, None)
    select_draft(next(iter(drafts), None))


def save_draft(draft):
    chunks = [chunk for chunk in draft["chunks"] if chunk["text"].strip()]
    if not chunks:
        st.error("没有可入库的分块，请检查解析结果。")
        return
    if not db.get_course(cid) or current_course_id() != cid:
        st.error("课程已变更，请重新选择课程。")
        return
    with st.spinner("正在建立课程索引…"):
        try:
            get_store(cid).add_document(chunks)
            db.save_document(draft["doc_id"], draft["doc_name"], draft["file_type"],
                             len(chunks), draft["size_kb"], cid)
        except Exception as exc:
            reload_all(cid)
            st.error(f"入库失败，请重试。{exc}")
            return
        discard(draft["doc_id"])
        reload_all(cid)
        get_engine(cid).refresh()
        st.session_state["_flash"] = f"已入库「{draft['doc_name']}」，共 {len(chunks)} 个分块。"
        st.rerun()


def update_chunk(chunk, key):
    chunk["text"] = st.session_state[key]


def editor(draft):
    chunks = draft["chunks"]
    with st.container(key="desk_editor"):
        panel_title("分块预览", f"共 {len(chunks)} 个分块")
        for i, chunk in enumerate(chunks):
            label = f"分块 {i + 1} · {chunk['locator']} · {chunk['knowledge_tag']}"
            if not chunk["heading"] and len(chunk["text"]) < 40:
                label += " · 疑似噪声"
            with st.expander(label):
                st.caption(f"标题：{chunk['heading'] or '无'}")
                key = f"chunk_text_{chunk['chunk_id']}"
                st.text_area("内容", chunk["text"], height=130, key=key,
                             on_change=update_chunk, args=(chunk, key))
                if st.button("删除此分块", key=f"remove_{chunk['chunk_id']}"):
                    chunks.pop(i)
                    st.rerun()
                st.caption(f"出处：{draft['doc_name']} · {chunk['locator']}")
        if st.button("确认入库", type="primary", key="save_from_editor"):
            save_draft(draft)


def summary(draft):
    did = draft["doc_id"]
    with st.container(key="desk_summary"):
        left, right = st.columns([3, 2], vertical_alignment="center")
        with left:
            panel_title("解析摘要", draft["doc_name"])
            if "error" in draft:
                st.write(draft["error"])
            else:
                chunks = draft["chunks"]
                noise = sum(1 for c in chunks if not c["heading"] and len(c["text"]) < 40)
                st.html(f'<div class="desk-meta">文件大小 {file_size(draft["size_kb"])}，'
                        f'共 <b>{len(chunks)}</b> 个分块，其中 <b>{noise}</b> 个疑似噪声。'
                        '<div>可在「查看分块」中编辑或删除内容。</div></div>')
        with right.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
            st.button("取消", key="cancel_upload", on_click=discard, args=(did,))
            if "error" in draft:
                if "data" in draft and st.button("重新解析", type="primary"):
                    parse_file(draft)
                    st.rerun()
            else:
                if st.button("收起分块" if workspace["expanded"] else "查看分块"):
                    workspace["expanded"] = not workspace["expanded"]
                    st.rerun()
                if st.button("确认入库", type="primary"):
                    save_draft(draft)
    if workspace["expanded"] and "chunks" in draft:
        editor(draft)


@st.dialog("查看分块", width="large")
def view_document(doc):
    st.write(doc["doc_name"])
    for i, chunk in enumerate(c for c in get_store(cid).chunks if c["doc_id"] == doc["doc_id"]):
        with st.expander(f"分块 {i+1} · {chunk['locator']}"):
            st.text(chunk["text"])


@st.dialog("删除资料")
def delete_document(doc):
    st.write(f"确认从当前课程删除「{doc['doc_name']}」及其分块？")
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("取消"):
            st.rerun()
        if st.button("确认删除", type="primary"):
            get_store(cid).delete_document(doc["doc_id"])
            db.delete_document(doc["doc_id"])
            reload_all(cid)
            st.session_state["_flash"] = "已删除该资料。"
            st.rerun()


term = f"（{course['term']}）" if course["term"] else ""
heading("上传建库", f"当前课程为「{course['name']}」{term}。资料解析完成后，请核对摘要并确认入库。")
if message := st.session_state.pop("_flash", None):
    st.success(message)

with st.container(key="desk_upload"):
    uploader_key = f"upload_{cid}_{workspace.get('revision', 0)}"
    uploaded = st.file_uploader("点击上传", type=["pptx", "docx", "pdf", "ppt", "doc"],
                                key=uploader_key, label_visibility="collapsed")
    st.html('<div class="desk-note">旧版 .ppt 或 .doc 文件请先另存为 .pptx 或 .docx 格式。</div>')
    if uploaded is not None:
        did = uuid.uuid4().hex[:12]
        filename = Path(uploaded.name).name
        draft = {"doc_id": did, "doc_name": filename, "file_type": Path(filename).suffix.lower(),
                 "size_kb": uploaded.size / 1024, "uploaded_at": datetime.now().timestamp()}
        if draft["file_type"] in parser.PARSERS and draft["size_kb"] <= 50 * 1024:
            draft["data"] = uploaded.getvalue()
        drafts[did] = draft
        select_draft(did)
        workspace["revision"] = workspace.get("revision", 0) + 1
        parse_file(draft)
        st.rerun()

if workspace["active"] in drafts:
    summary(drafts[workspace["active"]])

records = list(drafts.values()) + db.list_documents(cid)
records.sort(key=lambda doc: doc["uploaded_at"], reverse=True)
widths = [36, 14, 16, 12, 22]
with st.container(key="desk_records", gap=None):
    with st.container(key="list_toolbar"):
        panel_title("上传记录", f"共 {len(records)} 份资料")
    table_header("文件名称 文件大小 解析状态 分块数 操作", widths)
    if not records:
        st.html('<div class="empty-hint">这门课还没有资料，请在上方上传文件。</div>')
    for doc in records:
        did = doc["doc_id"]
        pending = did in drafts
        selected = did == workspace["active"]
        if "error" in doc:
            status, tone, count = "解析失败", "failed", "—"
        elif pending:
            status, tone, count = "待确认", "waiting", len(doc["chunks"])
        else:
            status, tone, count = "已入库", "done", doc["chunk_count"]
        with st.container(key="row_current" if selected else f"row_file_{did}"):
            cells = st.columns(widths, gap=None, vertical_alignment="center")
            cells[0].html(f'<div class="desk-name"><span class="desk-file"></span>{escape(doc["doc_name"])}</div>')
            cells[1].html(file_size(doc["size_kb"]))
            cells[2].html(f'<span class="desk-status {tone}">{status}</span>')
            cells[3].html(str(count))
            with cells[4].container(horizontal=True, gap="small"):
                if pending:
                    label = "查看原因" if "error" in doc else "查看摘要"
                    st.button(label, key=f"open_{did}", on_click=select_draft, args=(did,))
                    if "error" in doc and "data" in doc and st.button("重新解析", key=f"retry_{did}"):
                        select_draft(did)
                        parse_file(doc)
                        st.rerun()
                else:
                    if st.button("查看分块", key=f"view_{did}"):
                        view_document(doc)
                    if st.button("删除", key=f"delete_doc_{did}"):
                        delete_document(doc)
