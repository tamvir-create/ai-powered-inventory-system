@echo off
setlocal
cd /d "%~dp0"

echo.
echo ============================================
echo  Smart Woven Pants Factory - AI Inventory
echo ============================================
echo.

set "ROOT=%~dp0"
set "VENV_PYTHON=%ROOT%.venv\Scripts\python.exe"
set "BACKEND=%ROOT%backend"
set "PG_SERVICE=postgresql-x64-19"

REM --- 1. PostgreSQL service ---
sc query %PG_SERVICE% 2>nul | findstr /I "RUNNING" >nul
if errorlevel 1 goto startpg
echo [1/5] PostgreSQL is already running.
goto pgdone
:startpg
echo [1/5] Starting PostgreSQL service...
net start %PG_SERVICE% >nul 2>&1
if errorlevel 1 echo       [WARN] Could not start %PG_SERVICE%. Make sure PostgreSQL is running.
if not errorlevel 1 echo       PostgreSQL started.
:pgdone

REM --- 2. .env check ---
if exist "%BACKEND%\.env" goto envok
if exist "%BACKEND%\.env.example" goto envcreate
echo [2/5] [ERROR] backend\.env not found.
pause
exit /b 1
:envcreate
copy "%BACKEND%\.env.example" "%BACKEND%\.env" >nul
echo [2/5] Created backend\.env from .env.example.
echo       Please edit it (passwords, JWT secret) and re-run start.bat.
pause
exit /b 1
:envok
echo [2/5] Environment file found.

REM --- 3. Python venv ---
if exist "%VENV_PYTHON%" goto venvok
echo [3/5] [ERROR] Python virtual environment not found at .venv
echo       Create it with: python -m venv .venv
pause
exit /b 1
:venvok
echo [3/5] Python virtual environment found.

REM --- 4. Seed users and materials ---
echo [4/5] Seeding users and materials (if missing)...
pushd "%BACKEND%"
"%VENV_PYTHON%" -m app.seed
popd

REM --- 5. Optional Ollama ---
findstr /I /C:"OLLAMA_ENABLED=true" "%BACKEND%\.env" >nul 2>&1
if errorlevel 1 goto skipollama
"%VENV_PYTHON%" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2)" >nul 2>&1
if errorlevel 1 goto startollama
echo       Ollama is already running.
goto skipollama
:startollama
echo       Ollama enabled but not running. Starting Ollama serve...
start "" ollama serve
ping -n 5 127.0.0.1 >nul
:skipollama

REM --- Start backend ---
echo [5/5] Starting backend on http://127.0.0.1:8000/
pushd "%BACKEND%"
start "Smart Woven Pants - Backend" "%VENV_PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
popd

echo.
echo Waiting for server to start...
ping -n 6 127.0.0.1 >nul

start "" "http://127.0.0.1:8000/"

echo.
echo ============================================
echo  App started. Open: http://127.0.0.1:8000/
echo  Swagger:  http://127.0.0.1:8000/docs
echo  Stop by closing the "Backend" window.
echo ============================================
echo.
pause
exit /b 0