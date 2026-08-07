@echo off
REM 矿物识别智能体 — 一键启动脚本
REM 双击运行即可同时启动前后端

setlocal

set ROOT=%~dp0
set BACKEND_DIR=%ROOT%
set FRONTEND_DIR=%ROOT%mineral-id-ui

echo ========================================
echo  矿物识别智能体 — 启动中
echo ========================================

REM 检查 Python
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.13+
    pause
    exit /b 1
)

REM 检查 Node
where node >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 Node.js，请先安装 Node.js 18+
    pause
    exit /b 1
)

REM 检查 MongoDB
echo [检查] MongoDB ...
ping -n 1 localhost >nul 2>nul
if errorlevel 1 (
    echo [警告] 无法 ping localhost，请确保 MongoDB 已启动
)

REM 检查 Ollama
echo [检查] Ollama ...
powershell -Command "try { (Invoke-WebRequest -Uri 'http://localhost:11434/api/tags' -TimeoutSec 3 -UseBasicParsing).StatusCode } catch { 0 }" > "%TEMP%\ollama_check.txt" 2>nul
findstr /C:"200" "%TEMP%\ollama_check.txt" >nul
if errorlevel 1 (
    echo [警告] Ollama 未运行或无法连接
)

REM 安装前端依赖（如未安装）
if not exist "%FRONTEND_DIR%\node_modules" (
    echo [安装] 前端依赖（首次运行较慢）...
    cd /d "%FRONTEND_DIR%"
    call npm install
    if errorlevel 1 (
        echo [错误] 前端依赖安装失败
        pause
        exit /b 1
    )
)

REM 启动后端（新窗口）
echo [启动] 后端服务（端口 8000）...
start "Mineral-ID Backend" cmd /k "cd /d %BACKEND_DIR% && python -m uvicorn api.main:app --host 127.0.0.1 --port 8000"

REM 等待 3 秒让后端先启动
timeout /t 3 /nobreak >nul

REM 启动前端（新窗口）
echo [启动] 前端服务（端口 5173）...
start "Mineral-ID Frontend" cmd /k "cd /d %FRONTEND_DIR% && npm run dev"

echo ========================================
echo  启动完成
echo  前端: http://localhost:5173/
echo  后端: http://localhost:8000/
echo  关闭对应窗口即可停止服务
echo ========================================

endlocal
pause
