@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto :failed
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed

".venv\Scripts\python.exe" -m scripts.seed_graph
if errorlevel 1 goto :failed

".venv\Scripts\python.exe" -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
exit /b %errorlevel%

:failed
echo RippleCity backend startup failed. Read the error above.
exit /b 1
