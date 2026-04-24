import sys
import subprocess

print("Hello World")
print(f"Python 版本号: {sys.version}")
print(f"Python 版本信息: {sys.version_info}")

try:
    conda_version = subprocess.check_output(["conda", "--version"], text=True).strip()
    print(f"Conda 版本号: {conda_version}")
except FileNotFoundError:
    print("未找到 conda 命令,请确认已安装 Anaconda 或 Miniconda")
except Exception as e:
    print(f"获取 conda 版本时出错: {e}")
