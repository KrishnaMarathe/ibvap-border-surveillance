@echo off
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
echo.
echo Installation complete.
echo Run run_windows.bat to start the SIH26187 Python server.
pause
