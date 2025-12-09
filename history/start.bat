@echo off

:: Freqtrade 历史数据服务 - Windows 启动脚本
:: 此脚本用于在Windows环境中启动服务

echo ========================================
echo Freqtrade 历史数据服务 - Windows 启动脚本
echo ========================================

:: 检查配置文件是否存在
if not exist config.yml (
    echo 错误: 配置文件 config.yml 不存在
    echo 请先复制 config.example.yml 并编辑配置
    echo 或运行 install.bat 进行初始部署
    pause
    exit /b 1
)

:: 确保必要的目录存在
echo 确保必要的目录存在...
mkdir logs 2>nul
mkdir data 2>nul
mkdir temp 2>nul
mkdir static 2>nul

:: 检查是否在虚拟环境中
if not defined VIRTUAL_ENV (
    echo 警告: 未检测到激活的虚拟环境
    if exist venv ( 
        echo 检测到虚拟环境，正在激活...
        call venv\Scripts\activate
    ) else (
        echo 警告: 未找到虚拟环境，使用系统Python
    )
) else (
    echo 使用激活的虚拟环境: %VIRTUAL_ENV%
)

:: 选择运行模式
echo.
echo 选择运行模式:
echo 1. 开发模式（Python 直接运行）
echo 2. 生产模式（Gunicorn）
echo 3. 后台运行（启动新窗口）

choice /c 123 /m "请输入选择: " 

set "selection=%errorlevel%"

echo.
echo ========================================
echo 启动服务...
echo ========================================

if %selection% equ 1 (
    echo 使用开发模式运行...
    echo 日志将输出到控制台和 logs\history_service.log
    python main.py
) else if %selection% equ 2 (
    echo 使用生产模式运行 (Gunicorn)...
    echo 请确保已安装 gunicorn: pip install gunicorn uvicorn
    
    :: 默认配置
    set "workers=4"
    set "host=0.0.0.0"
    set "port=8080"
    
    :: 尝试从配置文件中读取端口（简单方式）
    for /f "tokens=2 delims=: " %%a in ('findstr /i "port: " config.yml') do set "port=%%a"
    for /f "tokens=2 delims=: " %%a in ('findstr /i "host: " config.yml') do set "host=%%a"
    
    echo 使用 %workers% 个工作进程，监听 %host%:%port%
    gunicorn -w %workers% -k uvicorn.workers.UvicornWorker ^
        --bind %host%:%port% ^
        --log-level info ^
        --access-logfile logs\access.log ^
        --error-logfile logs\error.log ^
        --capture-output ^
        "main:create_app()"
) else if %selection% equ 3 (
    echo 使用后台模式运行（新窗口）...
    start "Freqtrade History Service" cmd /k "python main.py"
    echo 服务已在新窗口启动
    echo 可以关闭当前窗口，服务将在新窗口继续运行
) else (
    echo 无效的选择，退出
    pause
    exit /b 1
)

pause