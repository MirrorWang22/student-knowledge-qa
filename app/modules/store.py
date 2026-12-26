# -*- coding: utf-8 -*-
"""
向量库与检索：离线 TF-IDF + 在线 Embedding API 双模式。
持久化用 pickle（单班级规模足够），零外部服务。
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np

import config


class VectorStore:
    """切块向量库：按课程隔离，支持本地 TF-IDF 与云端 Embedding 两种方式。"""

    def __init__(self, course_id: str = "default"):
        self.course_id = course_id
        self.chunks: list[dict] = []
        self.matrix: np.ndarray | None = None
        self.vectorizer = None
        self.mode = "offline"

    @property
    def _vpath(self) -> Path:
        return config.vector_path(self.course_id)

    @property
    def _cpath(self) -> Path:
        return config.chunks_path(self.course_id)

    # ---------- 向量化 ----------
    def _vectorize_offline(self, texts: list[str]) -> np.ndarray:
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vectorizer = TfidfVectorizer(
            tokenizer=config.tokenize,
            token_pattern=None,
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True,
        )
        m = self.vectorizer.fit_transform(texts).toarray().astype(np.float32)
        self.mode = "offline"
        return m

    def _vectorize_online(self, texts: list[str]) -> np.ndarray:
        import urllib.request
        vecs = []
        for i in range(0, len(texts), 16):
            batch = texts[i:i + 16]
            payload = json.dumps({
                "model": config.EMBED_MODEL,
                "input": batch,
            }).encode("utf-8")
            req = urllib.request.Request(
                config.EMBED_BASE_URL.rstrip("/") + "/embeddings",
                data=payload,
                headers={
                    "Authorization": f"Bearer {config.EMBED_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for item in sorted(data["data"], key=lambda x: x["index"]):
                vecs.append(item["embedding"])
        m = np.array(vecs, dtype=np.float32)
        # 归一化
        norms = np.linalg.norm(m, axis=1, keepdims=True) + 1e-9
        self.mode = "online"
        return m / norms

    def build(self, chunks: list[dict]) -> int:
        self.chunks = chunks
        texts = [c["text"] for c in chunks]
        if not texts:
            # 删除最后一份资料后，同步清空磁盘索引，防止重载时又读回旧分块。
            self.matrix = None
            self.vectorizer = None
            self.save()
            return 0
        if config.is_online() and config.EMBED_API_KEY:
            try:
                self.matrix = self._vectorize_online(texts)
            except Exception:
                self.matrix = self._vectorize_offline(texts)
        else:
            self.matrix = self._vectorize_offline(texts)
        self.save()
        return len(chunks)

    # ---------- 检索 ----------
    def vector_search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        if self.matrix is None or not self.chunks:
            return []
        if self.mode == "offline" and self.vectorizer is not None:
            qv = self.vectorizer.transform([query]).toarray().astype(np.float32)[0]
        else:
            qv = self._embed_one(query)
        if qv is None:
            return []
        qn = np.linalg.norm(qv) + 1e-9
        scores = (self.matrix @ qv) / (np.linalg.norm(self.matrix, axis=1) + 1e-9) / qn
        idx = np.argsort(-scores)[:top_k]
        return [(int(i), float(scores[i])) for i in idx if scores[i] > 0]

    def _embed_one(self, query: str) -> np.ndarray | None:
        try:
            import urllib.request
            payload = json.dumps({"model": config.EMBED_MODEL, "input": [query]}).encode()
            req = urllib.request.Request(
                config.EMBED_BASE_URL.rstrip("/") + "/embeddings",
                data=payload,
                headers={"Authorization": f"Bearer {config.EMBED_API_KEY}",
                         "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode())
            return np.array(data["data"][0]["embedding"], dtype=np.float32)
        except Exception:
            # 在线失败时退回离线向量（若可用）
            if self.vectorizer is not None:
                return self.vectorizer.transform([query]).toarray().astype(np.float32)[0]
            return None

    # ---------- 持久化 ----------
    def save(self):
        with open(self._vpath, "wb") as f:
            pickle.dump({
                "chunks": self.chunks,
                "matrix": self.matrix,
                "vectorizer": self.vectorizer,
                "mode": self.mode,
            }, f)
        with open(self._cpath, "w", encoding="utf-8") as f:
            json.dump(self.chunks, f, ensure_ascii=False, indent=1)

    def load(self) -> bool:
        """加载本课程的索引；若不存在则尝试从旧版单课程索引一次性迁移。"""
        if not self._vpath.exists() and self.course_id == "default":
            self._migrate_legacy()
        if not self._vpath.exists():
            return False
        try:
            with open(self._vpath, "rb") as f:
                d = pickle.load(f)
            self.chunks = d["chunks"]
            self.matrix = d["matrix"]
            self.vectorizer = d["vectorizer"]
            self.mode = d.get("mode", "offline")
            return bool(self.chunks)
        except Exception:
            return False

    def _migrate_legacy(self):
        """把旧版 VECTOR_DIR 根目录的 index.npz/chunks.json 搬到默认课程目录。"""
        import shutil
        legacy_v = config.LEGACY_VECTOR_PATH
        legacy_c = config.LEGACY_CHUNKS_PATH
        if legacy_v.exists():
            shutil.move(str(legacy_v), str(self._vpath))
            if legacy_c.exists():
                shutil.move(str(legacy_c), str(self._cpath))

    def add_document(self, chunks: list[dict]) -> int:
        """增量加入某文档的切块，全量重建索引（单班规模可接受）。"""
        self.chunks = [c for c in self.chunks if c.get("doc_id") != chunks[0]["doc_id"]] if chunks else self.chunks
        all_chunks = self.chunks + chunks
        return self.build(all_chunks)

    def delete_document(self, doc_id: str) -> int:
        self.chunks = [c for c in self.chunks if c.get("doc_id") != doc_id]
        return self.build(self.chunks)

    def get_chunk(self, idx: int) -> dict | None:
        return self.chunks[idx] if 0 <= idx < len(self.chunks) else None
