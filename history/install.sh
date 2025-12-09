#!/bin/bash

# Freqtrade 历史数据服务 - 一键部署脚本
# 此脚本用于自动安装依赖、配置环境并启动服务

echo "========================================"
echo "Freqtrade 历史数据服务 - 一键部署脚本"
echo "========================================"

# 检查是否以管理员权限运行（Linux/Mac）
if [ "$(id -u)" != "0" ] && [ "$OSTYPE" != "msys" ] && [ "$OSTYPE" != "win32" ]; then
   echo "警告: 此脚本应以管理员权限运行，以确保所有依赖正确安装"
   read -p "是否继续？(y/n): " -n 1 -r
   echo
   if [[ ! $REPLY =~ ^[Yy]$ ]]; then
       exit 1
   fi
fi

# 创建必要的目录
echo "创建必要的目录..."
mkdir -p logs data temp static

# 检查 Python 是否已安装
echo "检查 Python 版本..."
python3 --version
if [ $? -ne 0 ]; then
    echo "错误: 未找到 Python3。请先安装 Python 3.8 或更高版本"
    exit 1
fi

# 检查 pip 是否已安装
echo "检查 pip..."
pip3 --version
if [ $? -ne 0 ]; then
    echo "错误: 未找到 pip3。请先安装 pip"
    exit 1
fi

# 创建虚拟环境（可选）
read -p "是否创建虚拟环境？(y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
    
    # 激活虚拟环境
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
    elif [ -f "venv/Scripts/activate" ]; then
        source venv/Scripts/activate
    fi
    
    # 更新 pip
    echo "更新 pip..."
    pip install --upgrade pip
fi

# 安装依赖
echo "安装项目依赖..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "警告: 部分依赖安装可能失败，请检查错误信息"
    read -p "是否继续？(y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# 创建示例配置文件（如果不存在）
if [ ! -f "config.yml" ]; then
    echo "创建配置文件..."
    cp config.example.yml config.yml
    echo "配置文件已创建: config.yml"
    echo "请根据需要编辑配置文件"
else
    echo "配置文件 config.yml 已存在"
fi

# 创建环境变量文件
echo "创建环境变量文件..."
cat > .env << EOF
# Freqtrade 历史数据服务环境变量
# 覆盖 config.yml 中的设置

# 基本设置
SERVICE_NAME="freqtrade-history-service"
LOG_LEVEL="INFO"

# API 设置
API_HOST="0.0.0.0"
API_PORT="8080"
API_KEY="your-api-key-here"

# 数据库设置（如果使用外部数据库）
# DB_HOST="localhost"
# DB_PORT="5432"
# DB_NAME="freqtrade_history"
# DB_USER="freqtrade"
# DB_PASSWORD="password"

# Redis 设置（如果使用 Redis）
# REDIS_HOST="localhost"
# REDIS_PORT="6379"
# REDIS_PASSWORD=""
# REDIS_DB="0"
EOF
echo ".env 文件已创建"

# 检查 Redis（可选）
echo "检查 Redis 连接..."
python3 -c "import redis; redis.Redis(host='localhost', port=6379).ping()" 2>/dev/null
if [ $? -eq 0 ]; then
    echo "Redis 连接成功"
else
    echo "警告: 无法连接到 Redis。如果需要使用 Redis 作为缓存或任务队列，请确保 Redis 已安装并运行"
    echo "安装 Redis 指南: https://redis.io/docs/getting-started/"
fi

# 启动服务提示
echo "\n========================================"
echo "部署完成！"
echo "========================================"
echo "要启动服务，请运行："
echo "  python main.py"
echo "\n或使用 gunicorn 生产模式："
echo "  gunicorn -w 4 -k uvicorn.workers.UvicornWorker 'main:create_app()'"
echo "\n配置文件位置: config.yml"
echo "日志文件位置: logs/history_service.log"
echo "========================================"

echo "\n是否现在启动服务？(y/n): "
read -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "启动服务..."
    python3 main.py
fi