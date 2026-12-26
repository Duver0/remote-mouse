@echo off
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv || goto :error
.venv\Scripts\python -m pip install -q -r requirements.txt || goto :error
start "" .venv\Scripts\pythonw app.py
exit /b
:error
echo Fallo la instalacion. Verifica que Python 3.10 o superior este instalado.
pause
