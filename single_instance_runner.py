#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
单实例运行器 - 防止多实例并发开仓
确保整个系统只有一个服务器实例在运行
"""

import os
import sys
import time
import signal
import socket
import subprocess
import atexit

class SingleInstanceGuard:
    """单实例保护类"""

    def __init__(self, lock_file_path):
        self.lock_file = lock_file_path
        self.pid_file = None
        self.locked = False

    def acquire_lock(self):
        """获取锁文件，防止多实例"""
        try:
            # 检查锁文件是否存在
            if os.path.exists(self.lock_file):
                with open(self.lock_file, 'r') as f:
                    old_pid = f.read().strip()

                # 检查旧PID的进程是否还在运行
                try:
                    os.kill(int(old_pid), 0)  # 发送信号0检查进程是否存在
                    print(f"ERROR: Another instance is already running with PID {old_pid}")
                    print(f"ERROR: Cannot start multiple instances!")
                    return False
                except (OSError, ValueError):
                    # 进程不存在，删除旧锁文件
                    print(f"INFO: Removing stale lock file from PID {old_pid}")
                    os.remove(self.lock_file)

            # 创建新的锁文件
            current_pid = str(os.getpid())
            with open(self.lock_file, 'w') as f:
                f.write(current_pid)

            # 确保程序退出时清理锁文件
            atexit.register(self.release_lock)

            self.locked = True
            print(f"INFO: Lock acquired with PID {current_pid}")
            return True

        except Exception as e:
            print(f"ERROR: Failed to acquire lock: {e}")
            return False

    def release_lock(self):
        """释放锁文件"""
        if self.locked and os.path.exists(self.lock_file):
            try:
                os.remove(self.lock_file)
                print("INFO: Lock released")
            except Exception as e:
                print(f"ERROR: Failed to release lock: {e}")

    def __del__(self):
        """析构函数确保锁被释放"""
        self.release_lock()

def check_port_available(port, host='127.0.0.1'):
    """检查端口是否可用"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            result = s.connect_ex((host, port))
            return result != 0
    except Exception:
        return False

def main():
    """主函数：单实例启动服务器"""

    # 配置
    LOCK_FILE = os.path.join(os.getcwd(), 'freqtrade_server.lock')  # 使用绝对路径确保稳定性
    SERVER_PORT = 8000  # 修改端口为8000
    SERVER_SCRIPT = 'integrated_server.py'
    
    # 确保环境变量传递给子进程
    env = os.environ.copy()
    env['PORT'] = str(SERVER_PORT)
    env['PYTHONIOENCODING'] = 'utf-8'  # 确保输出编码正确

    print("="*80)
    print("Freqtrade 单实例启动器")
    print("="*80)

    # 1. 检查单实例锁
    print("\n[1/4] Checking single instance lock...")
    guard = SingleInstanceGuard(LOCK_FILE)
    if not guard.acquire_lock():
        print("\nERROR: Cannot start server - another instance is already running!")
        print("SOLUTION: Stop the existing instance or wait for it to exit.")
        sys.exit(1)

    # 2. 检查端口可用性
    print("\n[2/4] Checking port {} availability...".format(SERVER_PORT))
    if not check_port_available(SERVER_PORT):
        print(f"\nERROR: Port {SERVER_PORT} is already in use!")
        print("SOLUTION: Make sure no other server is using this port.")
        sys.exit(1)
    else:
        print(f"  Port {SERVER_PORT} is available")

    # 3. 检查服务器文件存在
    print("\n[3/4] Checking server script...")
    if not os.path.exists(SERVER_SCRIPT):
        print(f"\nERROR: Server script '{SERVER_SCRIPT}' not found!")
        sys.exit(1)
    else:
        print(f"  Server script found: {SERVER_SCRIPT}")

    # 4. 启动服务器
    print("\n[4/4] Starting server...")
    print("="*80)

    try:
        # 确保服务器脚本存在且可执行
        if not os.path.isfile(SERVER_SCRIPT):
            raise FileNotFoundError(f"服务器脚本不存在: {SERVER_SCRIPT}")
            
        # 启动服务器进程 - 使用字节模式避免编码问题
        process = subprocess.Popen(
            [sys.executable, SERVER_SCRIPT],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=False,  # 使用字节模式
            bufsize=1,
            env=env,  # 传递环境变量
            creationflags=0 if sys.platform != 'win32' else subprocess.CREATE_NEW_PROCESS_GROUP  # Windows兼容性
        )

        print(f"\n" + "="*80)
        print("系统启动成功！")
        print("="*80)
        print(f"\n服务信息:")
        print(f"   - Web界面: http://127.0.0.1:{SERVER_PORT}")
        print(f"   - API接口: http://127.0.0.1:{SERVER_PORT}/api/v1/")
        print(f"   - 健康检查: http://127.0.0.1:{SERVER_PORT}/health")
        print("="*80)
        print("\n实时日志输出 (按 Ctrl+C 停止):")
        print("-"*80)

        # 实时输出日志 - 手动处理编码
        try:
            for line in iter(process.stdout.readline, b''):
                # 尝试多种编码解码，确保稳定性
                try:
                    # 首先尝试UTF-8
                    decoded_line = line.decode('utf-8')
                except UnicodeDecodeError:
                    try:
                        # 然后尝试系统默认编码
                        decoded_line = line.decode(sys.stdout.encoding or 'utf-8', 'replace')
                    except:
                        # 最后使用替换策略
                        decoded_line = line.decode('utf-8', 'replace')
                
                # 输出处理后的行
                print(decoded_line.rstrip())
        except KeyboardInterrupt:
            print("\n" + "="*80)
            print("收到停止信号，正在关闭服务器...")
            
            # 优雅关闭进程
            try:
                # 先尝试终止
                process.terminate()
                
                # 等待进程结束
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    print("服务器未正常关闭，强制终止...")
                    # 在Windows上使用taskkill更可靠
                    if sys.platform == 'win32':
                        os.system(f'taskkill /F /T /PID {process.pid}')
                    else:
                        process.kill()
            except Exception as kill_error:
                print(f"关闭进程时出错: {kill_error}")

        finally:
            guard.release_lock()
            print("Server stopped and lock released")

    except Exception as e:
        print(f"\n错误: 启动服务器失败: {e}")
        # 确保锁被释放
        try:
            guard.release_lock()
        except:
            pass
        # 清理可能的进程资源
        if 'process' in locals():
            try:
                process.terminate()
                process.wait(timeout=2)
            except:
                pass
        sys.exit(1)

if __name__ == '__main__':
    main()
