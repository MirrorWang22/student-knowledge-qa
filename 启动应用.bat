@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   学生知识问答系统 - 启动脚本
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 未找到虚拟环境，正在创建...
    python -m venv .venv
    echo [2/3] 安装依赖中（首次较慢，请耐心等待）...
    .venv\Scripts\python -m pip install -r requirements.txt
) else (
    echo [√] 虚拟环境已存在
)

echo [3/3] 启动应用...
echo.
echo 浏览器将自动打开 http://localhost:8501
echo 关闭窗口即可停止服务
echo.
.venv\Scripts\python -m streamlit run app/app.py --server.port 8501 --browser.gatherUsageStats false
pause
