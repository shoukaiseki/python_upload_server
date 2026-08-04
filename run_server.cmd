@echo off
chcp 65001 >nul
title 文件服务器启动脚本

echo ========================================
echo   文件服务器启动脚本
echo ========================================
echo.

REM 记录执行本脚本时的原始工作目录（即执行 run_server.cmd 时所在目录）
set "ORIGINAL_DIR=%CD%"

REM 切换到脚本所在目录，确保能找到 run_server.py 及相关文件
cd /d "%~dp0"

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

REM 启动服务器（默认共享执行 run_server.cmd 时的目录，用户显式传 -p 会覆盖默认值）
echo [信息] 启动文件服务器...
echo [信息] 共享目录: %ORIGINAL_DIR%
echo.

python run_server.py -p "%ORIGINAL_DIR%" %*

pause
