@echo off
chcp 65001 >nul
title Python 文件服务器启动脚本

echo ========================================
echo   Python 文件服务器启动脚本
echo ========================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到Python，请先安装Python
    pause
    exit /b 1
)

echo [信息] Python版本:
python --version
echo.

REM 检查依赖是否安装
echo [信息] 检查依赖...
pip show flask >nul 2>&1
if errorlevel 1 (
    echo [提示] 依赖未安装，正在安装...
    pip install flask werkzeug
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
    echo [成功] 依赖安装完成
) else (
    echo [成功] 依赖已安装
)
echo.

REM 启动服务器
echo [信息] 启动文件服务器...
echo.

python file_server.py

pause
