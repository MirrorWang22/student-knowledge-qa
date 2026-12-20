# -*- coding: utf-8 -*-
"""
结构化切块：把解析单元切成 400-800 字的块，携带完整元数据。
结构优先于长度：以解析单元（页/章节）为边界，超长单元才二次切分。
"""
from __future__ import annotations

import re
from typing import Any

from modules.parser import is_noise
import config

KEYWORD_HINTS = {
    "遍历": "树的遍历", "层序": "树的遍历", "先序": "树的遍历", "中序": "树的遍历", "后序": "树的遍历",
    "拓扑": "图", "最短路径": "图", "并查集": "图", "哈夫曼": "树",
    "快速排序": "排序", "归并排序": "排序", "复杂度": "算法分析",
    "栈": "栈与队列", "队列": "栈与队列", "递归": "栈与队列",
}


def guess_knowledge_tag(text: str, heading: str = "") -> str:
    """基于关键词规则推断知识点标签（无LLM时的轻量方案）。"""
    hay = heading + " " + text[:300]
    for kw, tag in KEYWORD_HINTS.items():
        if kw in hay:
            return tag
    return "其他"


def _split_long(text: str, size: int, overlap: int) -> list[str]:
    """按句子边界切分长文本，带重叠。"""
    sents = re.split(r"(?<=[。！？；\n])", text)
    sents = [s for s in sents if s.strip()]
    chunks, cur = [], ""
    for s in sents:
        if len(cur) + len(s) <= size:
            cur += s
        else:
            if cur:
                chunks.append(cur.strip())
            # 重叠：取上一块尾部
            tail = cur[-overlap:] if overlap else ""
            cur = tail + s
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def build_chunks(units: list[dict], doc_id: str, doc_name: str) -> list[dict]:
    """将解析单元转为切块列表，每块带完整元数据。"""
    chunks: list[dict] = []
    for u in units:
        text = u.get("text", "")
        if not text or is_noise(text):
            continue
        heading = u.get("heading", "")
        parts = ([text] if len(text) <= config.CHUNK_SIZE
                 else _split_long(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP))
        for pi, part in enumerate(parts):
            if len(part) < 12:
                continue
            chunks.append({
                "chunk_id": f"{doc_id}-{len(chunks):04d}",
                "doc_id": doc_id,
                "doc_name": doc_name,
                "locator": u.get("locator", ""),
                "heading": heading,
                "knowledge_tag": guess_knowledge_tag(part, heading),
                "text": part,
                "order": u.get("order", 0) * 100 + pi,
            })
    return chunks


def editable_view(chunks: list[dict]) -> list[dict]:
    """给前端解析预览用的精简视图。"""
    return [
        {k: c[k] for k in ("chunk_id", "locator", "heading", "knowledge_tag", "text")}
        for c in chunks
    ]
