# -*- coding: utf-8 -*-
"""
SQLite 数据层：课程表、文档表、问答日志表、反馈。
所有数据按 course_id 隔离；看板统计基于问答日志聚合，可限定课程。
"""
from __future__ import annotations

import sqlite3
import time
from contextlib import contextmanager
from typing import Any

import config

DEFAULT_COURSE_ID = "default"
# 课程标识色候选（十六进制）
COURSE_COLORS = ["#277DD2", "#00CED1", "#E2BD84", "#D96F66", "#7A90E0", "#3BA272"]


@contextmanager
def conn():
    # 多用户并发：WAL 允许读写并行，busy_timeout 让写操作排队等待而非直接报 database is locked。
    c = sqlite3.connect(str(config.DB_PATH), check_same_thread=False, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=15000")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def _columns(c: sqlite3.Connection, table: str) -> set[str]:
    """返回表已有列名集合。"""
    return {r["name"] for r in c.execute(f"PRAGMA table_info({table})").fetchall()}


def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS courses(
            course_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            term TEXT DEFAULT '',
            color TEXT DEFAULT '#277DD2',
            created_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users(
            user_id TEXT PRIMARY KEY,
            role TEXT NOT NULL,          -- teacher | student
            account TEXT NOT NULL,       -- 工号或学号
            name TEXT NOT NULL,
            created_at REAL NOT NULL,
            UNIQUE(role, account)
        );
        CREATE TABLE IF NOT EXISTS favorites(
            fav_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            course_id TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            sources TEXT DEFAULT '[]',
            created_at REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_fav_user ON favorites(user_id, course_id);
        CREATE TABLE IF NOT EXISTS documents(
            doc_id TEXT PRIMARY KEY,
            doc_name TEXT NOT NULL,
            file_type TEXT,
            chunk_count INTEGER DEFAULT 0,
            uploaded_at REAL NOT NULL,
            size_kb REAL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS qa_logs(
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            student_anon TEXT NOT NULL,
            raw_query TEXT NOT NULL,
            rewritten_query TEXT,
            answer TEXT,
            sources TEXT,
            scores TEXT,
            rejected INTEGER DEFAULT 0,
            mode TEXT,
            feedback TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_qa_ts ON qa_logs(ts);
        CREATE INDEX IF NOT EXISTS idx_qa_fb ON qa_logs(feedback);
        """)

        # ---- 平滑迁移：给旧表补 course_id 列 ----
        if "course_id" not in _columns(c, "documents"):
            c.execute("ALTER TABLE documents ADD COLUMN course_id TEXT DEFAULT 'default'")
        if "course_id" not in _columns(c, "qa_logs"):
            c.execute("ALTER TABLE qa_logs ADD COLUMN course_id TEXT DEFAULT 'default'")

        # 确保默认课程存在（承载旧数据与未选课程时的兜底）
        c.execute(
            "INSERT OR IGNORE INTO courses(course_id,name,term,color,created_at) VALUES(?,?,?,?,?)",
            (DEFAULT_COURSE_ID, "默认课程", "未设置", COURSE_COLORS[0], time.time()),
        )


# ---------- 课程 ----------
def list_courses() -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT * FROM courses ORDER BY created_at ASC").fetchall()
    return [dict(r) for r in rows]


def courses_with_stats() -> list[dict]:
    """一次查询课程列表及已入库资料统计，保留没有资料的课程。"""
    with conn() as c:
        rows = c.execute("""
            SELECT c.*, COUNT(d.doc_id) AS doc_count, MAX(d.uploaded_at) AS last_upload
            FROM courses c LEFT JOIN documents d ON c.course_id = d.course_id
            GROUP BY c.course_id ORDER BY c.created_at
        """).fetchall()
    return [dict(row) for row in rows]


def get_course(course_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM courses WHERE course_id=?", (course_id,)).fetchone()
    return dict(r) if r else None


def save_course(course_id: str, name: str, term: str = "", color: str = COURSE_COLORS[0]):
    with conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO courses(course_id,name,term,color,created_at) VALUES(?,?,?,?,?)",
            (course_id, name, term, color, time.time()),
        )


def create_course(name: str, term: str = "", color: str = COURSE_COLORS[0]) -> str:
    import uuid
    cid = uuid.uuid4().hex[:10]
    save_course(cid, name, term, color)
    return cid


def update_course(course_id: str, name: str, term: str, color: str):
    with conn() as c:
        c.execute("UPDATE courses SET name=?,term=?,color=? WHERE course_id=?",
                  (name, term, color, course_id))


def delete_course(course_id: str) -> bool:
    """删除课程及其文档、问答日志。默认课程不可删除。"""
    if course_id == DEFAULT_COURSE_ID:
        return False
    with conn() as c:
        c.execute("DELETE FROM qa_logs WHERE course_id=?", (course_id,))
        c.execute("DELETE FROM documents WHERE course_id=?", (course_id,))
        c.execute("DELETE FROM courses WHERE course_id=?", (course_id,))
    return True


def course_doc_count(course_id: str) -> int:
    with conn() as c:
        r = c.execute("SELECT COUNT(*) AS n FROM documents WHERE course_id=?", (course_id,)).fetchone()
    return int(r["n"])


# ---------- 用户 ----------
def login_or_create(role: str, account: str, name: str) -> dict:
    """首次输入自动建档；已存在则校验姓名并返回。返回 {'user':..., 'is_new':...} 或抛错。"""
    import uuid
    account = account.strip()
    name = name.strip()
    if role not in ("teacher", "student"):
        raise ValueError("身份无效")
    if not account or not name:
        raise ValueError("账号和姓名不能为空")
    with conn() as c:
        r = c.execute(
            "SELECT * FROM users WHERE role=? AND account=?", (role, account)
        ).fetchone()
        if r:
            if r["name"] != name:
                raise ValueError(f"账号 {account} 对应的姓名不是「{name}」，请核对")
            return {"user": dict(r), "is_new": False}
        uid = uuid.uuid4().hex[:12]
        now = time.time()
        c.execute(
            "INSERT INTO users(user_id,role,account,name,created_at) VALUES(?,?,?,?,?)",
            (uid, role, account, name, now),
        )
        # 同一连接内查询，避免事务未提交导致读不到
        return {"user": {"user_id": uid, "role": role, "account": account,
                         "name": name, "created_at": now}, "is_new": True}


def get_user(user_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    return dict(r) if r else None


# ---------- 收藏（错题本）----------
def add_favorite(user_id: str, course_id: str, question: str, answer: str,
                 sources: list[dict]) -> int:
    import json
    with conn() as c:
        # 去重：同一用户同一课程同一问题不重复收藏
        exists = c.execute(
            "SELECT fav_id FROM favorites WHERE user_id=? AND course_id=? AND question=?",
            (user_id, course_id, question),
        ).fetchone()
        if exists:
            return int(exists["fav_id"])
        cur = c.execute(
            """INSERT INTO favorites(user_id,course_id,question,answer,sources,created_at)
               VALUES(?,?,?,?,?,?)""",
            (user_id, course_id, question, answer,
             json.dumps(sources, ensure_ascii=False), time.time()),
        )
        return int(cur.lastrowid)


def list_favorites(user_id: str, course_id: str | None = None) -> list[dict]:
    with conn() as c:
        if course_id is None:
            rows = c.execute(
                "SELECT * FROM favorites WHERE user_id=? ORDER BY created_at DESC", (user_id,)
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM favorites WHERE user_id=? AND course_id=? ORDER BY created_at DESC",
                (user_id, course_id),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_favorite(fav_id: int):
    with conn() as c:
        c.execute("DELETE FROM favorites WHERE fav_id=?", (fav_id,))


# ---------- 文档 ----------
def save_document(doc_id: str, doc_name: str, file_type: str, chunk_count: int,
                  size_kb: float, course_id: str = DEFAULT_COURSE_ID):
    with conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO documents
               (doc_id,doc_name,file_type,chunk_count,uploaded_at,size_kb,course_id)
               VALUES(?,?,?,?,?,?,?)""",
            (doc_id, doc_name, file_type, chunk_count, time.time(), size_kb, course_id),
        )


def list_documents(course_id: str | None = None) -> list[dict]:
    with conn() as c:
        if course_id is None:
            rows = c.execute("SELECT * FROM documents ORDER BY uploaded_at DESC").fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM documents WHERE course_id=? ORDER BY uploaded_at DESC",
                (course_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def delete_document(doc_id: str):
    with conn() as c:
        c.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))


# ---------- 问答日志 ----------
def log_qa(raw_query: str, rewritten: str, answer: str, sources: list[dict],
           scores: list[float], rejected: bool, mode: str,
           student_anon: str = "stu-001", course_id: str = DEFAULT_COURSE_ID) -> int:
    import json
    with conn() as c:
        cur = c.execute(
            """INSERT INTO qa_logs(ts,student_anon,raw_query,rewritten_query,answer,
               sources,scores,rejected,mode,feedback,course_id)
               VALUES(?,?,?,?,?,?,?,?,?,'',?)""",
            (time.time(), student_anon, raw_query, rewritten, answer,
             json.dumps(sources, ensure_ascii=False), json.dumps(scores),
             1 if rejected else 0, mode, course_id),
        )
        return int(cur.lastrowid)


def set_feedback(log_id: int, feedback: str):
    with conn() as c:
        c.execute("UPDATE qa_logs SET feedback=? WHERE log_id=?", (feedback, log_id))


def get_log(log_id: int) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM qa_logs WHERE log_id=?", (log_id,)).fetchone()
    return dict(r) if r else None


def recent_logs(limit: int = 50, course_id: str | None = None) -> list[dict]:
    with conn() as c:
        if course_id is None:
            rows = c.execute("SELECT * FROM qa_logs ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM qa_logs WHERE course_id=? ORDER BY ts DESC LIMIT ?",
                (course_id, limit),
            ).fetchall()
    return [dict(r) for r in rows]


# ---------- 看板统计 ----------
def normalize_query(q: str) -> str:
    """问题归一化：去标点、去空格、统一问法，用于聚类。"""
    import re
    q = re.sub(r"[，。！？、；：''\"\"（）()\s]", "", q)
    q = q.replace("请问", "").replace("一下", "").replace("怎么", "如何")
    return q


def dashboard_stats(days: int = 30, course_id: str | None = None) -> dict:
    import json
    since = time.time() - days * 86400
    with conn() as c:
        if course_id is None:
            rows = c.execute("SELECT * FROM qa_logs WHERE ts>=?", (since,)).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM qa_logs WHERE ts>=? AND course_id=?", (since, course_id)
            ).fetchall()
    logs = [dict(r) for r in rows]

    # 高频问题聚类：归一化后字符串相似合并
    groups: dict[str, dict] = {}
    for lg in logs:
        key = normalize_query(lg["raw_query"])
        target = None
        for k, g in groups.items():
            if key == k or (len(key) > 4 and key in k) or (len(k) > 4 and k in key):
                target = k
                break
        if target is None:
            import jieba
            ks = set(jieba.lcut(key))
            for k, g in groups.items():
                gs = set(jieba.lcut(k))
                jac = len(ks & gs) / (len(ks | gs) + 1e-9)
                if jac >= 0.6:
                    target = k
                    break
        if target is None:
            groups[key] = {"display": lg["raw_query"], "count": 1, "sample": lg}
        else:
            groups[target]["count"] += 1

    hot = sorted(groups.values(), key=lambda x: -x["count"])[:10]
    for h in hot:
        lg = h["sample"]
        try:
            srcs = json.loads(lg["sources"] or "[]")
            h["source"] = f"{srcs[0]['doc_name']} {srcs[0]['locator']}" if srcs else ""
        except Exception:
            h["source"] = ""

    # 资料缺口：rejected=1 或 feedback='资料里没有'
    gaps = [lg for lg in logs if lg["rejected"] or lg["feedback"] == "资料里没有"]
    gap_groups: dict[str, dict] = {}
    for lg in gaps:
        key = normalize_query(lg["raw_query"])
        if key in gap_groups:
            gap_groups[key]["count"] += 1
            if lg["ts"] > gap_groups[key]["ts"]:
                gap_groups[key]["ts"] = lg["ts"]
        else:
            gap_groups[key] = {"display": lg["raw_query"], "count": 1, "ts": lg["ts"]}
    gap_list = sorted(gap_groups.values(), key=lambda x: -x["count"])[:10]

    # 知识点薄弱分布：按 sources 里的 heading/tag 聚合
    tag_count: dict[str, int] = {}
    for lg in logs:
        try:
            srcs = json.loads(lg["sources"] or "[]")
        except Exception:
            srcs = []
        for s in srcs[:1]:
            tag = s.get("heading") or s.get("doc_name") or "未分类"
            tag_count[tag] = tag_count.get(tag, 0) + 1
    weak = sorted(tag_count.items(), key=lambda x: -x[1])[:8]

    active_students = len({lg["student_anon"] for lg in logs})
    return {
        "total": len(logs),
        "active_students": active_students,
        "hot_count": len(groups),
        "gap_count": len(gap_groups),
        "hot": hot,
        "gaps": gap_list,
        "weak": weak,
        "recent": logs[:20],
    }
