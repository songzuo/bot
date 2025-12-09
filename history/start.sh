#!/bin/bash

# Freqtrade 历史数据服务 - 启动脚本
# 此脚本用于在生产环境中启动服务

echo "========================================"
echo "Freqtrade 历史数据服务 - 启动脚本"
echo "========================================"

# 检查配置文件是否存在
if [ ! -f "config.yml" ]; then
    echo "错误: 配置文件 config.yml 不存在"
    echo "请先复制 config.example.yml 并编辑配置"
    echo "或运行 install.sh 进行初始部署"
    exit 1
fi

# 确保必要的目录存在
echo "确保必要的目录存在..."
mkdir -p logs data temp static

# 检查是否在虚拟环境中
if [ -z "$VIRTUAL_ENV" ]; then
    echo "警告: 未检测到激活的虚拟环境"
    if [ -d "venv" ]; then
        echo "检测到虚拟环境，正在激活..."
        if [ -f "venv/bin/activate" ]; then
            source venv/bin/activate
        elif [ -f "venv/Scripts/activate" ]; then
            source venv/Scripts/activate
        fi
    else
        echo "警告: 未找到虚拟环境，使用系统Python"
    fi
else
    echo "使用激活的虚拟环境: $VIRTUAL_ENV"
fi

# 选择运行模式
echo "\n选择运行模式:"
echo "1. 开发模式（Python 直接运行）"
echo "2. 生产模式（Gunicorn）"
echo "3. 后台运行（nohup）"
read -p "请输入选择 [1-3]: " mode

echo "\n========================================"
echo "启动服务..."
echo "========================================"

case $mode in
    1)
        echo "使用开发模式运行..."
        echo "日志将输出到控制台和 logs/history_service.log"
        python main.py
        ;;
    2)
        echo "使用生产模式运行 (Gunicorn)..."
        echo "请确保已安装 gunicorn: pip install gunicorn uvicorn"
        
        # 默认配置
        workers=4
        host="0.0.0.0"
        port=8080
        
        # 读取配置文件中的端口（如果存在）
        if command -v yq > /dev/null; then
            port=$(yq eval '.api.port // 8080' config.yml)
            host=$(yq eval '.api.host // "0.0.0.0"' config.yml)
        else
            echo "警告: yq 命令未找到，使用默认配置"
        fi
        
        echo "使用 $workers 个工作进程，监听 $host:$port"
        gunicorn -w $workers -k uvicorn.workers.UvicornWorker \
            --bind $host:$port \
            --log-level info \
            --access-logfile logs/access.log \
            --error-logfile logs/error.log \
            --capture-output \
            "main:create_app()"
        ;;
    3)
        echo "使用后台模式运行 (nohup)..."
        
        # 检查 nohup 是否可用
        if ! command -v nohup > /dev/null; then
            echo "错误: nohup 命令不可用，请使用其他模式"
            exit 1
        fi
        
        echo "服务将在后台运行，日志输出到 nohup.out"
        nohup python main.py > nohup.out 2>&1 &
        echo "服务已启动，进程ID: $!"
        echo "可以使用 'tail -f nohup.out' 查看日志"
        echo "使用 'kill $!' 停止服务"
        ;;
    *)
        echo "无效的选择，退出"
        exit 1
        ;;
esac