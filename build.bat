@echo off
setlocal
cd /d "%~dp0"
pyinstaller --noconfirm --windowed --name "PythonDesktopNotes" run.py
echo Build finished. Check dist\PythonDesktopNotes\
