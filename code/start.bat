@echo off
REM �����ʴ� - һ�������ű�
REM ˫�����У�����������������(8001) + ǰ��(5600)

setlocal
set "ROOT=%~dp0"
set "BACKEND_DIR=%ROOT%"
set "FRONTEND_DIR=%ROOT%mineral-id-ui"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"

REM ---- ��ȡ�������ݸ����ã���ѡ��.env.local ����⣩----
if exist "%ROOT%.env.local" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%ROOT%.env.local") do set "%%A=%%B"
)

echo ============================================
echo  �����ʴ� - ������
echo ============================================

REM ---- ������⻷�� ----
if not exist "%VENV_PY%" (
    echo [����] δ�ҵ����⻷��: .venv
    echo        ������ code Ŀ¼ִ��:
    echo           python -m venv .venv
    echo           .venv\Scripts\pip install -e .
    pause
    exit /b 1
)

REM ---- ��� MongoDB ----
echo [���] MongoDB ...
"%VENV_PY%" -c "import socket;s=socket.socket();s.settimeout(2);s.connect(('127.0.0.1',27017));s.close()" >nul 2>nul
if errorlevel 1 (
    echo        MongoDB δ���У���������...
    net start MongoDB >nul 2>nul
    if errorlevel 1 echo [����] �޷����� MongoDB�����ֶ�����������
) else (
    echo        MongoDB ����
)

REM ---- ��� Ollama ----
echo [���] Ollama ...
powershell -NoProfile -Command "try { (Invoke-WebRequest -Uri 'http://localhost:11434/api/tags' -TimeoutSec 3 -UseBasicParsing).StatusCode } catch { 0 }" > "%TEMP%\ollama_check.txt" 2>nul
findstr /C:"200" "%TEMP%\ollama_check.txt" >nul
if errorlevel 1 (
    echo [����] Ollama δ���У�����������Ӱ��
) else (
    echo        Ollama ����
)

REM ---- ���ǰ������ ----
if not exist "%FRONTEND_DIR%\node_modules" (
    echo [��װ] ǰ���������״ν�����...
    cd /d "%FRONTEND_DIR%"
    call npm install
    if errorlevel 1 (
        echo [����] ǰ��������װʧ��
        pause
        exit /b 1
    )
)

REM ---- ������ˣ�����Ŀ .venv������ϵͳ python��----
echo [����] ���  http://localhost:8001
start "Mineral-ID Backend" cmd /k "cd /d %BACKEND_DIR% && .venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8001"

timeout /t 3 /nobreak >nul

REM ---- 图片识别服务（独立 Python 环境，Xception + FastSAM）----
set "RECOGNIZER_DIR=%ROOT%..\..\图片识别"
if exist "%RECOGNIZER_DIR%\.venv\Scripts\python.exe" (
    powershell -NoProfile -Command "if (-not (Get-NetTCPConnection -LocalPort 8010 -State Listen -ErrorAction SilentlyContinue)) { exit 1 }" >nul 2>nul
    if errorlevel 1 (
        start "Mineral-ID Recognizer" cmd /k "cd /d "%RECOGNIZER_DIR%" && .venv\Scripts\python.exe -m uvicorn api.api:app --host 127.0.0.1 --port 8010"
    )
) else (
    echo [提示] 未找到图片识别环境，图片附件将提示识别服务未启动
)

REM ---- ����ǰ�� ----
echo [����] ǰ��  http://localhost:5600
start "Mineral-ID Frontend" cmd /k "cd /d %FRONTEND_DIR% && npm run dev -- --host 127.0.0.1"

echo ============================================
echo  �������
echo   ǰ��:   http://localhost:5600/
echo   ����ĵ�: http://localhost:8001/docs
echo   �رն�Ӧ���ڼ���ֹͣ����
echo ============================================
endlocal
pause
