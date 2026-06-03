@echo off
setlocal
cd /d "%~dp0"

echo Iniciando BV Tax Engine...
echo.

echo [1/2] Backend Flask em http://127.0.0.1:5001
start "BV Tax Engine - Backend" cmd /k "py -B app.py"

echo [2/2] Frontend em http://127.0.0.1:3034
start "BV Tax Engine - Frontend" cmd /k "cd /d frontend && npm run dev -- --host 127.0.0.1 --port 3034"

echo.
echo Abra http://127.0.0.1:3034
pause
