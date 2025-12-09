import os
import subprocess
import sys

def install_dependency_with_user(package):
    """使用用户级安装指定依赖包"""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", 
             "--user",
             "-i", "https://pypi.tuna.tsinghua.edu.cn/simple/", 
             "--trusted-host", "pypi.tuna.tsinghua.edu.cn",
             package],
            capture_output=True,
            text=True,
            timeout=120
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

def main():
    target_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    os.chdir(target_dir)
    
    # 使用用户级安装和镜像源
    print("=== 使用用户级安装依赖 ===")
    # 指定最新稳定版本（根据PyPI，当前最新是1.14）
    install_result = install_dependency_with_user("rapidjson==1.14")
    if install_result["success"]:
        print("✅ rapidjson安装成功")
        if install_result["stdout"]:
            print("安装输出：", install_result["stdout"])
    else:
        print("❌ rapidjson安装失败", file=sys.stderr)
        if install_result.get("stderr"):
            print("错误信息：", install_result["stderr"], file=sys.stderr)
        return
    
    # 重新尝试启动程序
    print("\n=== 重新启动程序 ===")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "freqtrade", "start"],
            capture_output=True,
            text=True,
            timeout=60
        )
        print(f"返回码：{result.returncode}")
        if result.stderr:
            print("错误输出：")
            print(result.stderr)
        else:
            print("🎉 程序启动成功！标准输出：")
            print(result.stdout)
    except Exception as e:
        print(f"启动失败：{str(e)}", file=sys.stderr)

if __name__ == "__main__":
    main()