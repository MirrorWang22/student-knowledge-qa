# -*- coding: utf-8 -*-
"""浏览器 cookie 持久化：让登录态跨刷新、跨服务重启、跨标签页保持。

Streamlit 的 session_state 绑定单个浏览器会话，服务重启或新开标签页会丢失。
这里用浏览器 cookie 记住 user_id（随机串，不含姓名学号），下次打开自动恢复。

- 读：st.context.cookies（服务端只读，1.36+ 支持）
- 写/删：通过 components.v1.html 注入同源 JS（srcdoc iframe 与父页面同源）
"""
from __future__ import annotations

import streamlit as st

COOKIE_NAME = "qa_user_id"
_MAX_AGE = 30 * 86400  # 30 天


def get_cookie(name: str = COOKIE_NAME) -> str | None:
    """从请求 cookie 中读取值；测试环境/无 cookie 时返回 None。"""
    try:
        cookies = st.context.cookies
        value = cookies.get(name)
        # 只允许真实字符串；测试环境或无 cookie 时 st.context.cookies 可能是 Mock
        return value if isinstance(value, str) and value else None
    except Exception:
        return None


def set_cookie(value: str, name: str = COOKIE_NAME, days: int = 30):
    """写入浏览器 cookie。通过隐藏 iframe 执行同源 JS。"""
    max_age = days * 86400
    js = f"""
    <script>
      document.cookie = "{name}={value}; path=/; max-age={max_age}; SameSite=Lax";
    </script>
    """
    st.components.v1.html(js, height=0, scrolling=False)


def delete_cookie(name: str = COOKIE_NAME):
    """删除浏览器 cookie。"""
    js = f"""
    <script>
      document.cookie = "{name}=; path=/; max-age=0; SameSite=Lax";
    </script>
    """
    st.components.v1.html(js, height=0, scrolling=False)
