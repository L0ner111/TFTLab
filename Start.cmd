@echo off
cd /d "%~dp0"
if exist dist\TFTLab\TFTLab.exe (start "" dist\TFTLab\TFTLab.exe & exit /b)
if exist TFTLab.exe (start "" TFTLab.exe & exit /b)
if exist .venv\Scripts\pythonw.exe (start "" .venv\Scripts\pythonw.exe desk.py & exit /b)
if defined TFTLAB_PYTHONW (start "" "%TFTLAB_PYTHONW%" desk.py & exit /b)
start "" pythonw.exe desk.py

