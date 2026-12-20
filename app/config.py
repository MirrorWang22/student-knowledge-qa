# -*- coding: utf-8 -*-
"""
全局配置：双模式设计
- 离线演示模式（默认，无需任何 API Key）：本地 TF-IDF 向量 + BM25 + 抽取式回答
- 在线真实模式（配置 API Key 后自动启用）：云端 Embedding + LLM 生成

切换完全自动：只要填了 LLM_API_KEY 且 MODE=online，即走真实模型。
"""
from __future__ import annotations

import os
from pathlib import Path


def _load_dotenv(path: Path):
    """轻量 .env 加载器：把 KEY=VALUE 写入环境变量（不覆盖已有的）。"""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


# ---------- 路径 ----------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_DIR = DATA_DIR / "db"
VECTOR_DIR = DATA_DIR / "vectorstore"

for _d in (DATA_DIR, UPLOAD_DIR, DB_DIR, VECTOR_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "app.db"
# 旧版单课程路径（仅用于一次性迁移）
LEGACY_VECTOR_PATH = VECTOR_DIR / "index.npz"
LEGACY_CHUNKS_PATH = VECTOR_DIR / "chunks.json"


def course_vector_dir(course_id: str) -> Path:
    """每门课程的独立向量索引目录。"""
    d = VECTOR_DIR / course_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def vector_path(course_id: str) -> Path:
    return course_vector_dir(course_id) / "index.pkl"


def chunks_path(course_id: str) -> Path:
    return course_vector_dir(course_id) / "chunks.json"

# 加载 .env（放在配置读取之前）
_load_dotenv(BASE_DIR / ".env")

# ---------- 运行模式 ----------
# online 需要下面 API 配置；否则自动降级为 offline
MODE = os.getenv("QA_MODE", "offline").lower()  # offline | online

# ---------- OpenAI 兼容 API 配置（DeepSeek / 通义 / 智谱 / Kimi 等均可） ----------
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

EMBED_API_KEY = os.getenv("EMBED_API_KEY", "")
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", LLM_BASE_URL)
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-v3")
EMBED_DIM = int(os.getenv("EMBED_DIM", "1024"))

# Rerank 可选，没有就用本地重排
RERANK_API_KEY = os.getenv("RERANK_API_KEY", "")
RERANK_BASE_URL = os.getenv("RERANK_BASE_URL", "")
RERANK_MODEL = os.getenv("RERANK_MODEL", "bge-reranker-v2-m3")


def is_online() -> bool:
    """是否启用真实模型模式"""
    return MODE == "online" and bool(LLM_API_KEY)


def effective_mode() -> str:
    return "online" if is_online() else "offline"


# ---------- 检索参数 ----------
CHUNK_SIZE = 700          # 目标块大小（字符）
CHUNK_OVERLAP = 90        # 块间重叠
TOP_K_RECALL = 20         # 每路召回数量
TOP_K_FINAL = 5           # 最终送入生成的块数
RELEVANCE_THRESHOLD = 0.12  # 低于此相关性判为"资料里没有"

# ---------- 稀疏检索中文分词 ----------
def tokenize(text: str) -> list[str]:
    """中文分词：jieba 词 + 字符 bigram 混合，兼顾短专有名词召回。"""
    stop = set("，。！？、；：''\"\"（）()《》【】 \n\t·—-….,!?:;\"'的了吗呢啊")
    s = "".join(ch for ch in text if ch not in stop and not ch.isspace())
    toks: list[str] = []
    try:
        import jieba
        toks += [t for t in jieba.lcut(s) if t.strip() and t not in stop]
    except Exception:
        pass
    # 字符 bigram：让"并查集"与"并查"能按"并查"重合
    toks += [s[i:i + 2] for i in range(len(s) - 1)]
    return toks or [s]
