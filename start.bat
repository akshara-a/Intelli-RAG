@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 exit /b 1
)

if not exist ".env" (
    echo Creating local environment file...
    copy /Y ".env.example" ".env" >nul
)

echo Installing dependencies...
.venv\Scripts\python.exe -m pip install -e .
if errorlevel 1 exit /b 1

set PYTHONPATH=src
echo Starting Intelli-RAG at http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn intellirag.main:app --reload
