@echo off
setlocal
cd /d "%~dp0"
if exist .venv\ocr set "PYTHONPATH=%CD%\.venv\ocr;%PYTHONPATH%"
python -m PyInstaller --collect-all winrt --noconfirm --clean --windowed --onedir --name TFTLab --icon app.ico --exclude-module numpy --exclude-module PIL desk.py || exit /b 1
for %%F in (app.ico client.qss comps.json stats_catalog.json rank_stats.json rank_details.zip stats_traits.json suyangwww.json trait-reference.json scene.jpg) do copy /Y %%F dist\TFTLab\ >nul || exit /b 1
xcopy icons dist\TFTLab\icons\ /I /E /Y >nul || exit /b 1
ISCC.exe setup.iss
