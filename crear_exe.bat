@echo off
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv || goto :error
.venv\Scripts\python -m pip install -q -r requirements.txt pyinstaller || goto :error
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name RemoteMouse --icon icon.ico --add-data "web;web" --add-data "icon.ico;." --hidden-import pystray._win32 app.py || goto :error
echo Listo: dist\RemoteMouse.exe
pause
exit /b
:error
echo Fallo la compilacion.
pause
