import os
import subprocess
import sys

def main():
    project_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    venv_path = os.path.join(project_dir, "venv")
    venv_python = os.path.join(venv_path, "Scripts", "python.exe")
    venv_pip = os.path.join(venv_path, "Scripts", "pip.exe")
    
    print("=== 最终解决方案：强制安装rapidjson ===")
    
    # 1. 检查虚拟环境pip是否存在
    if not os.path.exists(venv_pip):
        print(f"❌ 虚拟环境pip不存在：{venv_pip}", file=sys.stderr)
        return
    
    # 2. 强制安装rapidjson
    print("正在安装rapidjson...")
    install_cmd = [
        venv_pip, "install", "--force-reinstall", "--no-cache-dir",
        "rapidjson==1.14",
        "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/",
        "--trusted-host", "pypi.tuna.tsinghua.edu.cn"
    ]
    result = subprocess.run(install_cmd, capture_output=True, text=True)
    
    if result.returncode == 0:
        print("✅ rapidjson安装成功！")
        print("安装日志：", result.stdout)
        
        # 3. 验证安装结果
        verify_cmd = [venv_python, "-c", "import rapidjson; print('Success! Version:', rapidjson.__version__)"]
        verify_result = subprocess.run(verify_cmd, capture_output=True, text=True)
        
        if verify_result.returncode == 0:
            print("✅ 验证成功：", verify_result.stdout)
            # 4. 启动程序
            print("正在启动程序...")
            start_cmd = [
                venv_python, "-m", "freqtrade", "start",
                "--config", os.path.join(project_dir, "user_data", "config.json")
            ]
            subprocess.run(start_cmd, stdout=sys.stdout, stderr=sys.stderr)
        else:
            print("❌ 验证失败：", verify_result.stderr, file=sys.stderr)
    else:
        print("❌ 安装失败：", result.stderr, file=sys.stderr)

if __name__ == "__main__":
    main()