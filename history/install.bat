@echo off

:: Freqtrade 历史数据服务 - Windows 一键部署脚本
:: 此脚本用于自动安装依赖、配置环境并启动服务

echo ========================================
echo Freqtrade 历史数据服务 - Windows 一键部署脚本
echo ========================================

:: 创建必要的目录
echo 创建必要的目录...
mkdir logs 2>nul
mkdir data 2>nul
mkdir temp 2>nul
mkdir static 2>nul

:: 检查 Python 是否已安装
echo 检查 Python 版本...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误: 未找到 Python。请先安装 Python 3.8 或更高版本
    echo 访问 https://www.python.org/downloads/ 下载
    pause
    exit /b 1
)

:: 检查 pip 是否已安装
echo 检查 pip...
pip --version >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误: 未找到 pip。请先安装 pip
    echo 可以通过 'python -m ensurepip --upgrade' 安装
    pause
    exit /b 1
)

:: 创建虚拟环境（可选）
choice /c YN /m "是否创建虚拟环境？" 
if %errorlevel% equ 1 (
    echo 创建虚拟环境...
    python -m venv venv
    
    :: 激活虚拟环境
    call venv\Scripts\activate
    
    :: 更新 pip
    echo 更新 pip...
    pip install --upgrade pip
)

:: 安装依赖
echo 安装项目依赖...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo 警告: 部分依赖安装可能失败，请检查错误信息
    choice /c YN /m "是否继续？" 
    if %errorlevel% equ 2 (
        exit /b 1
    )
)

:: 创建示例配置文件（如果不存在）
if not exist config.yml (
    echo 创建配置文件...
    if exist config.example.yml (
        copy config.example.yml config.yml
    )
    echo 配置文件已创建: config.yml
    echo 请根据需要编辑配置文件
) else (
    echo 配置文件 config.yml 已存在
)

:: 创建环境变量文件
echo 创建环境变量文件...
( echo # Freqtrade 历史数据服务环境变量
  echo # 覆盖 config.yml 中的设置
  echo.
  echo # 基本设置
  echo SERVICE_NAME=freqtrade-history-service
  echo LOG_LEVEL=INFO
  echo.
  echo # API 设置
  echo API_HOST=0.0.0.0
  echo API_PORT=8080
  echo API_KEY=your-api-key-here
  echo.
  echo # 数据库设置（如果使用外部数据库）
  echo # DB_HOST=localhost
  echo # DB_PORT=5432
  echo # DB_NAME=freqtrade_history
  echo # DB_USER=freqtrade
  echo # DB_PASSWORD=password
  echo.
  echo # Redis 设置（如果使用 Redis）
  echo # REDIS_HOST=localhost
  echo # REDIS_PORT=6379
  echo # REDIS_PASSWORD=
  echo # REDIS_DB=0
) > .env
echo .env 文件已创建

:: 检查 Redis（可选）
echo 检查 Redis 连接...
python -c "import redis; try: redis.Redis(host='localhost', port=6379).ping(); print('Redis 连接成功')
except Exception as e: print('警告: 无法连接到 Redis。请确保 Redis 已安装并运行')" 2>nul

:: 启动服务提示
echo.
echo ========================================
echo 部署完成！
echo ========================================
echo 要启动服务，请运行：
echo   python main.py
echo.
echo 或使用 gunicorn 生产模式：
echo   gunicorn -w 4 -k uvicorn.workers.UvicornWorker "main:create_app()"
echo.
echo 配置文件位置: config.yml
echo 日志文件位置: logs\history_service.log
echo ========================================

echo.
echo 是否现在启动服务？(Y/N): 
choice /c YN /m "请选择: " 
if %errorlevel% equ 1 (
    echo 启动服务...
    python main.py
)

pause