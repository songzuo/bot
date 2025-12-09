import os
import subprocess
import sys

def check_config_file(target_dir):
    """检查配置文件是否存在"""
    config_files = ["config.json", "config.yml", "user_data/config.json", "user_data/config.yml"]
    for config in config_files:
        config_path = os.path.join(target_dir, config)
        if os.path.exists(config_path):
            print(f"✅ 找到配置文件: {config_path}")
            return config_path
    print("❌ 未找到配置文件！Freqtrade需要config.json或config.yml才能启动", file=sys.stderr)
    return None

def main():
    target_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    os.chdir(target_dir)
    
    # Step1: 检查配置文件
    config_path = check_config_file(target_dir)
    if not config_path:
        return
    
    # Step2: 获取虚拟环境Python路径
    venv_python = os.path.join(target_dir, "venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f"❌ 虚拟环境不存在: {venv_python}", file=sys.stderr)
        return
    
    # Step3: DEBUG级别启动程序（带配置文件）
    print("\n=== DEBUG模式启动程序 ===")
    try:
        result = subprocess.run(
            [venv_python, "-m", "freqtrade", "start", 
             "--config", config_path,
             "--log-level", "DEBUG"],
            capture_output=True,
            text=True,
            timeout=120
        )
        print(f"返回码: {result.returncode}")
        if result.stdout:
            print("\n=== 标准输出（DEBUG日志）===")
            print(result.stdout)
        if result.stderr:
            print("\n=== 错误输出 ===")
            print(result.stderr, file=sys.stderr)
    except Exception as e:
        print(f"\n❌ 启动失败: {str(e)}", file=sys.stderr)

if __name__ == "__main__":
    main()