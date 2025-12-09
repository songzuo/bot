import os
import subprocess
import time
import sys

def main():
    project_dir = r"E:\iflow\bot2\freqtrade-2025.10"
    os.chdir(project_dir)
    
    # Paths
    venv_python = os.path.join(project_dir, "venv", "Scripts", "python.exe")
    config_path = os.path.join(project_dir, "user_data", "config.json")
    log_file_path = os.path.join(project_dir, "freqtrade_start_debug.log")
    
    # Validate prerequisites
    if not os.path.exists(venv_python):
        print(f"❌ Virtual env Python not found: {venv_python}", file=sys.stderr)
        return
    if not os.path.exists(config_path):
        print(f"❌ Config file missing: {config_path}", file=sys.stderr)
        return
    
    print("=== Full Error Capture Mode ===")
    print(f"Log file will be saved to: {log_file_path}")
    print("Running with DEBUG log level - full output will be captured\n")
    
    try:
        # Open log file for writing
        with open(log_file_path, "w", encoding="utf-8") as log_file:
            # Start program with DEBUG logging
            process = subprocess.Popen(
                [
                    venv_python, "-m", "freqtrade", "start",
                    "--config", config_path,
                    "--log-level", "DEBUG",  # Max log detail
                    "--verbose"
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Capture and log output
            start_time = time.time()
            while process.poll() is None:
                line = process.stdout.readline()
                if line:
                    # Add timestamp to console output
                    timestamp = time.strftime("%H:%M:%S", time.localtime())
                    console_line = f"[{timestamp}] {line.strip()}"
                    print(console_line)
                    
                    # Write raw line to log file (without timestamp for accuracy)
                    log_file.write(line)
                    log_file.flush()  # Ensure immediate write to file
                
                time.sleep(0.1)
            
            # Capture remaining output
            remaining_output = process.stdout.read()
            if remaining_output:
                print(remaining_output.strip())
                log_file.write(remaining_output)
            
            # Final status
            if process.returncode == 0:
                print("\n✅ Program completed successfully!")
            else:
                print(f"\n❌ Program exited with error code: {process.returncode}")
                print(f"Full error details saved to: {log_file_path}")
                print("Please check the log file for the complete traceback.")
    
    except KeyboardInterrupt:
        print("\n⚠️ Monitoring stopped by user.")
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}", file=sys.stderr)

if __name__ == "__main__":
    main()