@echo off
chcp 65001 >nul

call conda activate python_demo
python file_server.py

pause
