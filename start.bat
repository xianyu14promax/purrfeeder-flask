@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo 正在创建虚拟环境并安装依赖，请稍候...
  python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

echo.
echo 正在启动 PurrFeeder 动态网站...
echo 浏览器打开：http://127.0.0.1:5000
echo 演示账号：admin / 123456（登录页可一键填入）
echo 按 Ctrl+C 可停止服务。
echo.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:5000'"
".venv\Scripts\python.exe" app.py
pause