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
"%PY%" -m pip install -r requirements-build.txt
if errorlevel 1 goto :error
"%PY%" -m unittest -v test_netcat
if errorlevel 1 goto :error
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name "Test-NetCatnection" --icon "assets\Test-NetCatnection.ico" --add-data "assets:assets" Test-NetCatnection.py
if errorlevel 1 goto :error
echo EXE creado en dist\Test-NetCatnection.exe
pause
exit /b 0

:error
echo No se pudo compilar Test-NetCatnection. Revisa los mensajes anteriores.
pause
exit /b 1
