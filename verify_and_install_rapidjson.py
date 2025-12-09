import os
import subprocess
import sys

def check_rapidjson_installed(venv_python):
    """检查虚拟环境中是否安装了rapidjson"""
    try:
        result = subprocess.run(
            [venv_python, "-c", "import rapidjson; print(rapidjson.__version__)"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            print(f"✅ rapidjson已安装，版本: {result.stdout.strip()}")
            return True
        else:
            print(f"❌ rapidjson未安装，错误: {result.stderr}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"❌ 检查失败: {e}", file=sys.stderr)
        return False

def main():
    target_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    os.chdir(target_dir)
    
    # Step1: 获取虚拟环境Python路径
    venv_python = os.path.join(target_dir, "venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f"❌ 虚拟环境不存在: {venv_python}", file=sys.stderr)
        return
    
    # Step2: 检查rapidjson是否安装
    if not check_rapidjson_installed(venv_python):
        print("\n=== 重新安装rapidjson ===")
        # 强制在虚拟环境中安装rapidjson
        subprocess.run(
            [venv_python, "-m", "pip", "install", "--force-reinstall", "rapidjson==1.14",
             "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/",
             "--trusted-host", "pypi.tuna.tsinghua.edu.cn"],
            check=True, capture_output=False
        )
        # 再次检查是否安装成功
        if not check_rapidjson_installed(venv_python):
            print("❌ 无法安装rapidjson，请手动检查环境", file=sys.stderr)
            return
    
    # Step3: 检查配置文件
    config_path = os.path.join(target_dir, "user_data", "config.json")
    if not os.path.exists(config_path):
        print(f"❌ 配置文件不存在: {config_path}", file=sys.stderr)
        return
    
    # Step4: 启动程序
    print("\n=== 启动程序 ===")
    subprocess.run(
        [venv_python, "-m", "freqtrade", "start", "--config", config_path],
        stdout=sys.stdout, stderr=sys.stderr, check=True
    )

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print(f"❌ 程序启动失败: {e}", file=sys.stderr)
    except Exception as e:
        print(f"❌ 发生意外错误: {e}", file=sys.stderr)