# -*- coding: utf-8 -*-
"""
文档解析：PPTX / DOCX / PDF -> 结构化单元（带位置元数据）
每个单元 = {text, locator, heading, order}
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

# 噪声模式：页眉页脚、版权、"第X页/共Y页"等
NOISE_PATTERNS = [
    re.compile(r"^第\s*\d+\s*页\s*/\s*共\s*\d+\s*页$"),
    re.compile(r"^版权所有|禁止转载|仅供内部|confidential", re.I),
    re.compile(r"^\d{1,3}$"),                       # 纯页码
    re.compile(r"^[—\-_=\s]{3,}$"),                # 分隔线
]


def is_noise(text: str) -> bool:
    t = text.strip()
    if not t:
        return True
    return any(p.search(t) for p in NOISE_PATTERNS)


def _clean(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_pptx(path: Path) -> list[dict]:
    """按幻灯片抽取，保留幻灯片序号；标题取首个占位符或最大字号文本。"""
    from pptx import Presentation
    prs = Presentation(str(path))
    units = []
    for idx, slide in enumerate(prs.slides, start=1):
        texts = []
        heading = ""
        # 优先取标题占位符
        try:
            if slide.shapes.title and slide.shapes.title.has_text_frame:
                heading = _clean(slide.shapes.title.text)
        except Exception:
            heading = ""
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            t = _clean(shape.text_frame.text)
            if not t or is_noise(t):
                continue
            if t == heading:
                continue
            texts.append(t)
        # 表格
        for shape in slide.shapes:
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells = [_clean(c.text) for c in row.cells]
                    texts.append(" | ".join(cells))
        body = "\n".join(texts)
        if body or heading:
            units.append({
                "text": (heading + "\n" + body).strip() if heading else body,
                "locator": f"第{idx}页",
                "slide": idx,
                "heading": heading,
                "order": idx,
            })
    return units


def parse_docx(path: Path) -> list[dict]:
    """按标题层级切分 DOCX，保留章节标题。"""
    from docx import Document
    doc = Document(str(path))
    units = []
    cur_heading = ""
    buf: list[str] = []
    order = 0

    def flush():
        nonlocal buf
        body = "\n".join(buf).strip()
        if body and not is_noise(body):
            units.append({
                "text": (cur_heading + "\n" + body).strip() if cur_heading else body,
                "locator": f"第{len(units)+1}节",
                "heading": cur_heading,
                "order": order,
            })
        buf = []

    for para in doc.paragraphs:
        t = _clean(para.text)
        if not t:
            continue
        style = (para.style.name or "").lower()
        is_heading = style.startswith("heading") or style.startswith("标题")
        if is_heading:
            flush()
            cur_heading = t
            order += 1
        elif not is_noise(t):
            buf.append(t)
    flush()

    # 表格
    for ti, table in enumerate(doc.tables, start=1):
        rows = []
        for row in table.rows:
            cells = [_clean(c.text) for c in row.cells]
            rows.append(" | ".join(cells))
        if rows:
            units.append({
                "text": "\n".join(rows),
                "locator": f"表{ti}",
                "heading": cur_heading,
                "order": 9000 + ti,
            })
    return units


def parse_pdf(path: Path) -> list[dict]:
    """PyMuPDF 按页提取，保留页码。"""
    import fitz
    doc = fitz.open(str(path))
    units = []
    for i, page in enumerate(doc, start=1):
        raw = page.get_text("text")
        # 按空行分段，去噪
        paras = [_clean(p) for p in re.split(r"\n\s*\n", raw)]
        paras = [p for p in paras if p and not is_noise(p)]
        if not paras:
            continue
        # 尝试从第一行推断小标题（短、无句号）
        first = paras[0]
        heading = first if len(first) <= 30 and "。" not in first else ""
        units.append({
            "text": "\n".join(paras),
            "locator": f"第{i}页",
            "page": i,
            "heading": heading,
            "order": i,
        })
    doc.close()
    return units


PARSERS = {
    ".pptx": parse_pptx,
    ".docx": parse_docx,
    ".pdf": parse_pdf,
}


def parse_document(path: str | Path, progress: Callable | None = None) -> list[dict]:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in PARSERS:
        raise ValueError(f"不支持的格式：{ext}，仅支持 PPTX / DOCX / PDF")
    units = PARSERS[ext](path)
    if progress:
        for i, _ in enumerate(units):
            progress(i + 1, len(units))
    return units
