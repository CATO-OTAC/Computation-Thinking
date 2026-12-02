@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Smart Travel Planner - Group 02 (Windows Launcher)

echo ============================================================
echo   SMART TRAVEL PLANNER - KHOI CHAY NHANH TREN WINDOWS
echo ============================================================
echo.

:: 1. Kiem tra Python 3.10+
set "PY_CMD="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3"

if not defined PY_CMD (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [ERROR] Khong tim thay Python 3.10 hoac 3.11 tren may nay!
    echo Vui long tai Python tai: https://www.python.org/downloads/
    echo Luu y: Tich chon "Add Python to PATH" khi cai dat.
    echo.
    pause
    exit /b 1
)

:: 2. Kiem tra / tao moi truong ao venv (tu xu ly neu copy venv tu Mac/may khac)
set "VENV_PY=venv\Scripts\python.exe"
if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys" >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Phat hien venv cu khong tuong thich. Dang tao lai...
        rmdir /s /q venv
    )
) else (
    if exist "venv" (
        echo [INFO] Phat hien thu muc venv tu he dieu hanh khac. Dang tao lai cho Windows...
        rmdir /s /q venv
    )
)

if not exist "%VENV_PY%" (
    echo [1/3] Dang tao moi truong ao Python ^(venv^)...
    %PY_CMD% -m venv venv
    if errorlevel 1 (
        echo [ERROR] Khong the tao moi truong ao venv.
        echo.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Moi truong ao venv da san sang.
)

:: 3. Kiem tra va cai dat thu vien phu thuoc
echo [2/3] Dang kiem tra thu vien phu thuoc...
"%VENV_PY%" -c "import fastapi, uvicorn, pydantic, dotenv, httpx" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Dang cai dat thu vien tu src\backend\requirements.txt...
    "%VENV_PY%" -m pip install -r src\backend\requirements.txt
    if errorlevel 1 (
        echo [ERROR] Cai dat thu vien that bai. Vui long kiem tra ket noi mang.
        echo.
        pause
        exit /b 1
    )
) else (
    echo [OK] Tat ca thu vien da duoc cai dat.
)

:: 4. Khoi dong may chu va tu dong mo trinh duyet
echo [3/3] Dang khoi dong may chu tai http://127.0.0.1:8000/ ...
echo        Trinh duyet se tu dong mo sau vai giay.
echo        Nhan Ctrl+C trong cua so nay de dung server.
echo ============================================================
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000/"
"%VENV_PY%" src\backend\main.py

echo.
echo [INFO] May chu da dung.
pause
