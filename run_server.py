#!/usr/bin/env python3
"""
文件服务器启动脚本 - 灵活指定共享目录

用法:
  python run_server.py              使用当前目录作为共享目录
  python run_server.py -p D:/share  指定共享目录路径
  python run_server.py --port 5566  自定义端口
"""
import argparse
import os
import sys

# 解析命令行参数
parser = argparse.ArgumentParser(description='文件服务器 - 启动脚本')
parser.add_argument('-p', '--path', help='共享目录路径（默认使用当前运行目录）')
parser.add_argument('--port', type=int, default=5550, help='服务端口号（默认 5550）')
args = parser.parse_args()

# 确定共享目录: 优先命令行参数，其次环境变量 FLASK_SHARED_FOLDER，最后当前目录
if args.path:
    shared_folder = os.path.abspath(args.path)
elif os.environ.get('FLASK_SHARED_FOLDER'):
    shared_folder = os.path.abspath(os.environ['FLASK_SHARED_FOLDER'])
else:
    shared_folder = os.path.abspath('.')

# 设置环境变量（让 file_server.py 可以读到）
os.environ['FLASK_SHARED_FOLDER'] = shared_folder

# 导入 file_server 模块（会执行模块顶层代码，但不会进 __main__ 块）
import file_server

# 覆盖共享目录配置
file_server.SHARED_FOLDER = shared_folder
file_server.app.config['SHARED_FOLDER'] = shared_folder

# 确保共享目录存在
os.makedirs(shared_folder, exist_ok=True)

# 启动服务器
port = args.port
print("=" * 60)
print("📁 文件服务器启动中... (支持上传&下载)")
print(f"📂 共享目录: {shared_folder}")
print(f"🌐 访问地址: http://localhost:{port}")
print("=" * 60)

file_server.app.run(host='0.0.0.0', port=port, debug=True)
