@echo off
setlocal
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\cli.py" %*
) else (
    python "%~dp0src\cli.py" %*
)
exit /b %errorlevel%
