@echo off
setlocal
cd /d "%~dp0"
if not exist desk.py goto packaged
if exist .venv\ocr set "PYTHONPATH=%CD%\.venv\ocr;%PYTHONPATH%"
set "runner=.venv\Scripts\pythonw.exe"
if exist "%runner%" goto source
set "runner=%TFTLAB_PYTHONW%"
if exist "%runner%" goto source
if exist .venv\pythonw.txt set /p runner=<.venv\pythonw.txt
if exist "%runner%" goto source
python -c "import PySide6" >nul 2>&1
if errorlevel 1 (
 echo Cannot run desk.py. Set TFTLAB_PYTHONW to a Python executable with PySide6 installed.
 pause
 exit /b 1
)
set "runner=pythonw.exe"
:source
if /i "%~1"=="--test-lineups" goto test
start "" "%runner%" "%CD%\desk.py"
exit /b
:test
"%runner:pythonw.exe=python.exe%" desk.py --test-lineups
exit /b %errorlevel%
:packaged
if exist TFTLab.exe (start "" TFTLab.exe & exit /b)
if exist dist\TFTLab\TFTLab.exe (start "" dist\TFTLab\TFTLab.exe & exit /b)
exit /b 1
