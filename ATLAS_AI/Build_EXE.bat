@echo off
cd /d %~dp0
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --name ATLAS --collect-all ddgs main.py
echo Build complete: dist\ATLAS.exe
pause
