@echo off
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install -r backend\requirements-base.txt
echo.
echo Base installation complete. This supports the Python server, OpenCV camera streaming,
echo face detection and fallback person detection. Install full requirements for YOLO vehicles.
pause
