@echo off
REM Build a standalone .exe for Windows.
REM Run this ON a Windows machine -- PyInstaller does not cross-compile.
REM For an automated build of all 3 platforms at once, see
REM .github/workflows/release.yml instead.
cd /d "%~dp0"

pip install -r requirements.txt
pip install -r requirements-build.txt

rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del GATE_PYQ_Viewer.spec 2>nul

pyinstaller --onefile --windowed --name GATE_PYQ_Viewer --icon assets\icon.ico main.py

echo.
echo Done. Executable is at dist\GATE_PYQ_Viewer.exe
