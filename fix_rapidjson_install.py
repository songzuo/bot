import subprocess
import os

def main():
    # Define paths
    project_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    venv_dir = os.path.join(project_dir, "venv")
    venv_pip_path = os.path.join(venv_dir, "Scripts", "pip.exe")
    venv_python_path = os.path.join(venv_dir, "Scripts", "python.exe")
    config_path = os.path.join(project_dir, "user_data", "config.json")

    # Step 1: Install rapidjson using venv's pip
    print("Installing rapidjson in virtual environment...")
    try:
        subprocess.run(
            [venv_pip_path, "install", "rapidjson"],
            check=True,
            capture_output=True,
            text=True
        )
        print("✅ Successfully installed rapidjson in virtual environment")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install rapidjson: {e.stderr}")
        return
    except FileNotFoundError:
        print(f"❌ Could not find pip in virtual environment at {venv_pip_path}")
        return

    # Step 2: Try starting Freqtrade again
    print("\nAttempting to start Freqtrade...")
    try:
        result = subprocess.run(
            [venv_python_path, "-m", "freqtrade", "start", "--config", config_path],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("✅ Freqtrade started successfully!")
        else:
            print(f"❌ Freqtrade failed to start. Error:\n{result.stderr}")
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")

if __name__ == "__main__":
    main()