@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 (
        python -m venv .venv
        if errorlevel 1 goto :error
    )
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :error
"%PY%" Test-NetCatnection.py
if errorlevel 1 goto :error
exit /b 0

:error
echo No se pudo iniciar Test-NetCatnection. Revisa Python y los mensajes anteriores.
pause
exit /b 1
