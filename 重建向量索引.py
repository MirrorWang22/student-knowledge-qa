# -*- coding: utf-8 -*-
"""
重建向量索引：从现有切块用当前配置的 embedding 模型重新向量化。

用途：切换 embedding 模型后（如从离线 TF-IDF 切到硅基流动 bge-m3），
必须用新模型重建索引，否则语义检索不会生效。

用法：双击本文件，或在项目根目录运行：
    .venv\\Scripts\\python 重建向量索引.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "app"))

import config
from modules.store import VectorStore


def test_embedding_api() -> int:
    """先测试 embedding 接口，返回向量维度；失败则抛错。"""
    import json
    import urllib.request

    payload = json.dumps({
        "model": config.EMBED_MODEL,
        "input": ["语义向量测试"],
    }).encode("utf-8")
    req = urllib.request.Request(
        config.EMBED_BASE_URL.rstrip("/") + "/embeddings",
        data=payload,
        headers={
            "Authorization": f"Bearer {config.EMBED_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return len(data["data"][0]["embedding"])


def main():
    # 支持命令行指定课程 id：python 重建向量索引.py <course_id>
    course_id = sys.argv[1] if len(sys.argv) > 1 else "default"
    print("=" * 56)
    print(f"重建向量索引 · 课程: {course_id}")
    print("=" * 56)

    if not config.EMBED_API_KEY:
        print("[错误] EMBED_API_KEY 为空，请先在 app/.env 填写硅基流动 API Key。")
        return
    print(f"服务地址: {config.EMBED_BASE_URL}")
    print(f"模型名称: {config.EMBED_MODEL}")
    print(f"Key 前缀: {config.EMBED_API_KEY[:8]}...")

    # 1. 测试接口连通性
    print("\n[1/3] 测试 embedding 接口...")
    try:
        dim = test_embedding_api()
        expected = config.EMBED_DIM
        print(f"  接口连通，返回维度 {dim}（配置期望 {expected}）")
        if dim != expected:
            print(f"  [警告] 维度与配置不一致，将自动按 {dim} 维重建。")
    except Exception as e:
        print(f"  [失败] {type(e).__name__}: {e}")
        print("  请检查 Key、Base URL、模型名是否正确，或是否已完成实名认证。")
        return

    # 2. 加载现有切块
    store = VectorStore(course_id)
    if not store.load() or not store.chunks:
        print("\n[错误] 未找到已有切块，请先上传资料建库。")
        return
    print(f"\n[2/3] 加载现有切块: {len(store.chunks)} 块")

    # 3. 用在线 embedding 重建
    print("[3/3] 用语义向量重建索引（可能需要 10-30 秒）...")
    n = store.build(store.chunks)
    print(f"\n完成: 共 {n} 块，向量模式 = {store.mode}，维度 = {store.matrix.shape[1]}")

    if store.mode != "online":
        print("[警告] 索引仍为离线模式，请检查配置。")
    else:
        print("语义向量已生效，重启 Streamlit 后即可使用。")


if __name__ == "__main__":
    main()
