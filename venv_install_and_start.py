import os
import subprocess
import sys

def create_venv(target_dir):
    """创建虚拟环境"""
    venv_path = os.path.join(target_dir, "venv")
    if not os.path.exists(venv_path):
        print("=== 创建虚拟环境 ===")
        result = subprocess.run(
            [sys.executable, "-m", "venv", venv_path],
            capture_output=True,
            text=True,
            timeout=60
        )
        if result.returncode != 0:
            print("❌ 虚拟环境创建失败", file=sys.stderr)
            print(result.stderr, file=sys.stderr)
            return None
        print("✅ 虚拟环境创建成功")
    return venv_path

def main():
    target_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    os.chdir(target_dir)
    
    # Step1: 创建虚拟环境
    venv_path = create_venv(target_dir)
    if not venv_path:
        return
    
    # Step2: 获取虚拟环境的Python路径
    venv_python = os.path.join(venv_path, "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f"❌ 虚拟环境Python不存在: {venv_python}", file=sys.stderr)
        return
    
    # Step3: 升级pip
    print("\n=== 升级pip ===")
    subprocess.run([venv_python, "-m", "pip", "install", "--upgrade", "pip"], check=True)
    
    # Step4: 安装所有依赖（含rapidjson）
    print("\n=== 安装项目依赖 ===")
    # 先安装rapidjson
    subprocess.run([venv_python, "-m", "pip", "install", "rapidjson==1.14", 
                   "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/", 
                   "--trusted-host", "pypi.tuna.tsinghua.edu.cn"], check=True)
    # 再安装requirements.txt中的所有依赖
    subprocess.run([venv_python, "-m", "pip", "install", "-r", "requirements.txt", 
                   "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/", 
                   "--trusted-host", "pypi.tuna.tsinghua.edu.cn"], check=True)
    
    # Step5: 启动程序
    print("\n=== 启动Freqtrade程序 ===")
    result = subprocess.run(
        [venv_python, "-m", "freqtrade", "start"],
        capture_output=True,
        text=True,
        timeout=60
    )
    print(f"返回码: {result.returncode}")
    if result.stdout:
        print("程序输出:\n", result.stdout)
    if result.stderr:
        print("程序错误输出:\n", result.stderr)

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print(f"执行失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"意外错误: {str(e)}", file=sys.stderr)