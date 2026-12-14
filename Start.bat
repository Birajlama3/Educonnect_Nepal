@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 python -m venv .venv || py -3 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
choice /c DR /m "D = Demo, R = Real CSV files"
if errorlevel 2 (
 .venv\Scripts\python.exe predict.py real
) else (
 .venv\Scripts\python.exe predict.py demo
)
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Check Python, internet or CSV errors above.
pause
exit /b 1
