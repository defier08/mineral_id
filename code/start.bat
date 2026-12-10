@echo off
REM 矿物问答 - 一键启动脚本
REM 双击运行：检查依赖并启动后端(8001) + 前端(5600)

setlocal
set "ROOT=%~dp0"
set "BACKEND_DIR=%ROOT%"
set "FRONTEND_DIR=%ROOT%mineral-id-ui"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"

REM ---- 读取本机数据根配置（可选，.env.local 不入库）----
if exist "%ROOT%.env.local" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%ROOT%.env.local") do set "%%A=%%B"
)

echo ============================================
echo  矿物问答 - 启动中
echo ============================================

REM ---- 检查虚拟环境 ----
if not exist "%VENV_PY%" (
    echo [错误] 未找到虚拟环境: .venv
    echo        请先在 code 目录执行:
    echo           python -m venv .venv
    echo           .venv\Scripts\pip install -e .
    pause
    exit /b 1
)

REM ---- 检查 MongoDB ----
echo [检查] MongoDB ...
"%VENV_PY%" -c "import socket;s=socket.socket();s.settimeout(2);s.connect(('127.0.0.1',27017));s.close()" >nul 2>nul
if errorlevel 1 (
    echo        MongoDB 未运行，尝试启动...
    net start MongoDB >nul 2>nul
    if errorlevel 1 echo [警告] 无法启动 MongoDB，请手动启动后重试
) else (
    echo        MongoDB 正常
)

REM ---- 检查 Ollama ----
echo [检查] Ollama ...
powershell -NoProfile -Command "try { (Invoke-WebRequest -Uri 'http://localhost:11434/api/tags' -TimeoutSec 3 -UseBasicParsing).StatusCode } catch { 0 }" > "%TEMP%\ollama_check.txt" 2>nul
findstr /C:"200" "%TEMP%\ollama_check.txt" >nul
if errorlevel 1 (
    echo [警告] Ollama 未运行，按需解读会受影响
) else (
    echo        Ollama 正常
)

REM ---- 检查前端依赖 ----
if not exist "%FRONTEND_DIR%\node_modules" (
    echo [安装] 前端依赖（首次较慢）...
    cd /d "%FRONTEND_DIR%"
    call npm install
    if errorlevel 1 (
        echo [错误] 前端依赖安装失败
        pause
        exit /b 1
    )
)

REM ---- 启动后端（用项目 .venv，勿用系统 python）----
echo [启动] 后端  http://localhost:8001
start "Mineral-ID Backend" cmd /k "cd /d %BACKEND_DIR% && .venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8001"

timeout /t 3 /nobreak >nul

REM ---- 启动前端 ----
echo [启动] 前端  http://localhost:5600
start "Mineral-ID Frontend" cmd /k "cd /d %FRONTEND_DIR% && npm run dev -- --host 127.0.0.1"

echo ============================================
echo  启动完成
echo   前端:   http://localhost:5600/
echo   后端文档: http://localhost:8001/docs
echo   关闭对应窗口即可停止服务
echo ============================================
endlocal
pause
