@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv || goto error
)
.venv\Scripts\python.exe -c "import fastapi,uvicorn" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt || goto error
.venv\Scripts\python.exe server.py --open
pause
exit /b
:error
echo Setup failed. Check Python 3.12 and your internet connection.
pause
