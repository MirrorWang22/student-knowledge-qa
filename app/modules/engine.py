# -*- coding: utf-8 -*-
"""
检索与生成引擎：BM25 + 向量 RRF 融合 -> 重排 -> 引导式生成。
- 离线：抽取式回答（从原文抽句 + 固定引导话术），绝不编造
- 在线：LLM 生成，强约束"仅依据资料 / 引导式 / 带出处"
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field

from rank_bm25 import BM25Okapi

import config
from modules.store import VectorStore


@dataclass
class AnswerResult:
    answer: str
    sources: list[dict] = field(default_factory=list)
    scores: list[float] = field(default_factory=list)
    rejected: bool = False
    mode: str = "offline"
    rewrite: str = ""

    def to_dict(self) -> dict:
        return {
            "answer": self.answer, "sources": self.sources, "scores": self.scores,
            "rejected": self.rejected, "mode": self.mode, "rewrite": self.rewrite,
        }


class QAEgine:
    def __init__(self, store: VectorStore):
        self.store = store
        self.bm25 = None
        self.bm25_idx: list[int] = []
        self._rebuild_bm25()

    def _rebuild_bm25(self):
        corpus = []
        self.bm25_idx = []
        for i, c in enumerate(self.store.chunks):
            toks = config.tokenize(c["heading"] + " " + c["text"])
            if toks:
                corpus.append(toks)
                self.bm25_idx.append(i)
        self.bm25 = BM25Okapi(corpus) if corpus else None

    def refresh(self):
        self._rebuild_bm25()

    # ---------- 多轮 query rewrite ----------
    def rewrite_query(self, query: str, history: list[dict]) -> str:
        if not history:
            return query
        # 指代检测：含"它/这个/那个/上面/刚才"等
        if not re.search(r"它|这个|那个|上面|刚才|前者|后者|其|此", query):
            return query
        if config.is_online():
            try:
                return self._llm_rewrite(query, history)
            except Exception:
                pass
        # 离线兜底：用上一轮的关键词补充
        last = history[-1].get("query", "")
        keywords = " ".join(config.tokenize(last)[:6])
        return f"{query} {keywords}".strip()

    def _llm_rewrite(self, query: str, history: list[dict]) -> str:
        ctx = "\n".join(f"用户：{h.get('query','')}\n助手：{h.get('answer','')[:200]}" for h in history[-3:])
        prompt = (
            "把最后一个问题改写成不依赖上下文的独立问题，只输出改写后的问题。\n\n"
            f"对话历史：\n{ctx}\n\n最后问题：{query}\n\n改写："
        )
        return self._call_llm(prompt, max_tokens=120).strip()

    # ---------- 混合检索 ----------
    def retrieve(self, query: str, top_k: int | None = None) -> list[tuple[int, float]]:
        top_k = top_k or config.TOP_K_RECALL
        if not self.store.chunks:
            return []

        # 向量召回
        vec_hits = self.store.vector_search(query, top_k)

        # BM25 召回
        bm_hits: list[tuple[int, float]] = []
        if self.bm25 is not None:
            toks = config.tokenize(query)
            scores = self.bm25.get_scores(toks)
            order = sorted(range(len(scores)), key=lambda i: -scores[i])[:top_k]
            mx = max(scores) + 1e-9
            bm_hits = [(self.bm25_idx[i], float(scores[i] / mx)) for i in order if scores[i] > 0]

        # RRF 融合
        rrf: dict[int, float] = {}
        k = 60
        for rank, (idx, _) in enumerate(vec_hits):
            rrf[idx] = rrf.get(idx, 0) + 1.0 / (k + rank + 1)
        for rank, (idx, _) in enumerate(bm_hits):
            rrf[idx] = rrf.get(idx, 0) + 1.0 / (k + rank + 1)

        # 归一化 RRF 到 0-1
        if not rrf:
            return []
        mx = max(rrf.values())
        fused = sorted(((idx, s / mx) for idx, s in rrf.items()), key=lambda x: -x[1])

        # 重排：在线用 rerank API，离线用词面覆盖加分
        if config.is_online() and config.RERANK_API_KEY:
            try:
                fused = self._api_rerank(query, fused)
            except Exception:
                fused = self._local_rerank(query, fused)
        else:
            fused = self._local_rerank(query, fused)

        return fused[: config.TOP_K_FINAL]

    def _local_rerank(self, query: str, hits: list[tuple[int, float]]) -> list[tuple[int, float]]:
        qtokens = set(config.tokenize(query))
        out = []
        for idx, s in hits:
            c = self.store.chunks[idx]
            ctokens = set(config.tokenize(c["heading"] + " " + c["text"][:400]))
            overlap = len(qtokens & ctokens) / (len(qtokens) + 1e-9)
            boost = min(overlap, 1.0) * 0.25
            out.append((idx, min(1.0, s * 0.8 + boost + s * 0.2)))
        return sorted(out, key=lambda x: -x[1])

    def _api_rerank(self, query: str, hits: list[tuple[int, float]]) -> list[tuple[int, float]]:
        import urllib.request
        docs = [self.store.chunks[i]["text"][:1200] for i, _ in hits]
        payload = json.dumps({
            "model": config.RERANK_MODEL, "query": query, "documents": docs,
        }).encode()
        req = urllib.request.Request(
            config.RERANK_BASE_URL.rstrip("/") + "/rerank",
            data=payload,
            headers={"Authorization": f"Bearer {config.RERANK_API_KEY}",
                     "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        scores = [d["relevance_score"] for d in data["results"]]
        return [(hits[i][0], float(s)) for i, s in enumerate(scores)]

    # ---------- 生成 ----------
    def answer(self, query: str, history: list[dict] | None = None) -> AnswerResult:
        history = history or []
        rewrite = self.rewrite_query(query, history)
        hits = self.retrieve(rewrite)

        # 拒答判定
        if not hits or hits[0][1] < config.RELEVANCE_THRESHOLD:
            return AnswerResult(
                answer="这部分内容在课程资料里没找到。建议换个问法试试，或直接问老师 / 补充相关资料。",
                sources=[], scores=[s for _, s in hits], rejected=True,
                mode=config.effective_mode(), rewrite=rewrite,
            )

        chunks = [self.store.chunks[i] for i, _ in hits]
        scores = [s for _, s in hits]
        sources = [{
            "chunk_id": c["chunk_id"], "doc_name": c["doc_name"],
            "locator": c["locator"], "heading": c["heading"],
            "text": c["text"][:200],
        } for c in chunks]

        if config.is_online():
            try:
                text = self._llm_answer(rewrite, chunks)
                return AnswerResult(text, sources, scores, False, "online", rewrite)
            except Exception:
                # 在线失败降级为抽取式
                text = self._extractive_answer(rewrite, chunks, scores)
                return AnswerResult("（模型调用失败，已用资料原文回答）\n" + text,
                                    sources, scores, False, "offline", rewrite)

        text = self._extractive_answer(rewrite, chunks, scores)
        return AnswerResult(text, sources, scores, False, "offline", rewrite)

    def _extractive_answer(self, query: str, chunks: list[dict], scores: list[float] | None = None) -> str:
        """抽取式引导回答：只从最相关块中抽句，按句级相关性严格过滤。
        离线模式不编造，只做"原文的精准摘录 + 引导话术"。
        """
        qtokens = set(config.tokenize(query))
        # 只取最相关的前2个块，避免无关内容混入
        focus = chunks[:2]
        sentences: list[tuple[float, str]] = []
        for c in focus:
            parts = re.split(r"(?<=[。！？；\n])", c["text"])
            for p in parts:
                p = p.strip()
                if len(p) < 12:
                    continue
                pt = set(config.tokenize(p))
                ov = len(qtokens & pt) / (len(qtokens) + 1e-9)
                if ov > 0.05:
                    sentences.append((ov, p))
        sentences.sort(key=lambda x: -x[0])
        picked = sentences[:4]

        if not picked:
            # 块相关但句级无重叠：退化为取最相关块的首句
            top = focus[0]
            first = re.split(r"(?<=[。！？；\n])", top["text"])[0].strip()
            picked = [(0.0, first)]

        lines = ["根据课程资料，我帮你梳理一下思路：", ""]
        for i, (_, s) in enumerate(picked, 1):
            lines.append(f"{i}. {s}")
        lines += ["", "你可以结合上面的思路自己推导一遍；如果还想深入某个点，可以继续问我。"]
        return "\n".join(lines)

    def _llm_answer(self, query: str, chunks: list[dict]) -> str:
        ctx = "\n\n".join(
            f"【资料{i}】来源：{c['doc_name']} {c['locator']}\n{c['text'][:1200]}"
            for i, c in enumerate(chunks, 1)
        )
        system = (
            "你是课程答疑助手。严格规则：\n"
            "1. 只使用【资料】中的内容作答，绝不编造资料外的信息。\n"
            "2. 采用引导式回答：给思路和关键点，不要直接给出完整作业答案或完整代码。\n"
            "3. 回答控制在 3-5 句 + 关键点列表，简洁清晰。\n"
            "4. 每个关键结论后用 [资料n] 标注来源。\n"
            "5. 如果资料不足以回答，明确说'课程资料里没找到'。\n"
        )
        return self._call_llm(f"{system}\n\n{ctx}\n\n学生问题：{query}\n\n回答：", max_tokens=600, system=system)

    def _call_llm(self, prompt: str, max_tokens: int = 600, system: str = "") -> str:
        import urllib.request
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = json.dumps({
            "model": config.LLM_MODEL,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.3,
        }).encode()
        req = urllib.request.Request(
            config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
            data=payload,
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}",
                     "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
        return data["choices"][0]["message"]["content"].strip()
