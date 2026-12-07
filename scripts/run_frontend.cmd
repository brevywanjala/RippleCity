@echo off
setlocal
cd /d "%~dp0..\frontend"

if not exist "node_modules" (
  call npm install
  if errorlevel 1 goto :failed
)

call npm run dev -- --host 127.0.0.1
exit /b %errorlevel%

:failed
echo RippleCity frontend startup failed. Read the error above.
exit /b 1
