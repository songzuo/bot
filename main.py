"""
主程序入口
整合所有模块，启动完整的智能交易系统
"""

import os
import time
import threading
import logging
from flask import Flask
from data_service import IntelligentRealDataService
from trading_engine import IntelligentTradingEngine
from api_routes import register_api_routes
from web_interface import setup_web_server
import config  # 导入配置文件

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局实例
data_service = None
trading_engine = None

# 状态标志
system_initialized = False


def force_reset_global_state():
    """强制重置所有全局状态 - 解决模块缓存问题"""
    global data_service, trading_engine, system_initialized

    logger.info("🔥 强制重置全局状态...")
    data_service = None
    trading_engine = None
    system_initialized = False
    logger.info("  ✅ 全局状态已重置")


def update_data_intelligently():
    """智能数据更新线程"""
    global data_service
    while True:
        try:
            if data_service:
                data_service.update_market_data()
                logger.info("智能数据更新完成")
            time.sleep(30)  # 30秒
        except Exception as e:
            logger.error(f"智能数据更新失败: {e}")
            time.sleep(60)  # 出错时等待1分钟


def initialize_system():
    """初始化系统组件"""
    global data_service, trading_engine, system_initialized

    # 🔥 终极修复：强制重置全局状态，防止模块缓存问题
    force_reset_global_state()

    logger.info("开始初始化系统...")

    # 🔥 关键修复：追踪实例ID，确保一致性
    logger.info(f"[追踪] force_reset后 - data_service: {id(data_service) if data_service else 'None'}, trading_engine: {id(trading_engine) if trading_engine else 'None'}")

    # 初始化服务
    logger.info("初始化数据服务...")
    data_service = IntelligentRealDataService()
    logger.info(f"[追踪] 数据服务实例ID: {id(data_service)}")

    logger.info("初始化智能交易引擎...")
    trading_engine = IntelligentTradingEngine(data_service)
    logger.info(f"[追踪] 交易引擎实例ID: {id(trading_engine)}")
    logger.info(f"[追踪] 交易引擎初始余额: {trading_engine.account_balance}")
    logger.info(f"[追踪] 交易引擎初始状态: is_running={trading_engine.is_running}")

    # 根据配置决定是否自动启动交易引擎
    logger.info(f"检查自动启动配置: AUTO_START_TRADING = {config.AUTO_START_TRADING}")
    if config.AUTO_START_TRADING:
        logger.info("根据配置自动启动智能交易引擎...")
        success, message = trading_engine.start_trading()
        logger.info(f"交易引擎启动结果: success={success}, message={message}")
        logger.info(f"交易引擎运行状态: is_running={trading_engine.is_running}")
        if trading_engine.is_running:
            logger.info("智能交易引擎已启动，将24小时不间断运行")
        else:
            logger.error("交易引擎启动失败")
    else:
        logger.info("交易引擎未自动启动，请通过Web界面或API手动启动")

    system_initialized = True
    logger.info("[追踪] 系统初始化完成 - main.py中的实例:")
    logger.info(f"  [追踪]   data_service ID: {id(data_service)}")
    logger.info(f"  [追踪]   trading_engine ID: {id(trading_engine)}")
    logger.info(f"  [追踪]   trading_engine 余额: {trading_engine.account_balance}")
    logger.info("系统初始化完成")


def create_app():
    """创建Flask应用"""
    global data_service, trading_engine

    # 确保系统已初始化
    if not system_initialized:
        initialize_system()

    # 创建Flask应用
    logger.info("初始化Flask应用...")
    logger.info(f"使用全局实例 - 数据服务: {type(data_service)}, 交易引擎: {type(trading_engine)}")
    logger.info(f"交易引擎状态: {trading_engine.is_running}, 交易历史: {len(trading_engine.trading_history) if hasattr(trading_engine, 'trading_history') else 0}")
    logger.info(f"当前持仓: {len(trading_engine.positions) if hasattr(trading_engine, 'positions') else 0}")
    
    # 使用正确的模板文件夹路径
    app = Flask(__name__, template_folder='templates')

    # 禁用调试模式以避免重启问题
    app.config['DEBUG'] = False

    # 必要的配置
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

    # 确保响应使用UTF-8编码
    @app.after_request
    def ensure_utf8(response):
        if response.content_type.startswith('text/html'):
            response.headers['Content-Type'] = 'text/html; charset=utf-8'
        return response

    # 设置Web服务器
    logger.info("设置Web服务器...")
    app = setup_web_server(data_service, trading_engine)

    return app


def main():
    """主函数 - 启动整个系统"""
    print("\n" + "="*80)
    print("Freqtrade 智能真实数据服务 - 模块化版本启动中...")
    print("="*80 + "\n")

    # 初始化系统
    initialize_system()

    # 创建Flask应用
    app = create_app()

    # 启动数据更新线程
    logger.info("启动智能数据更新线程...")
    data_thread = threading.Thread(target=update_data_intelligently, daemon=True)
    data_thread.start()

    # 打印启动信息
    print("\n" + "="*80)
    print("系统启动成功！")
    print("="*80)
    print("\n服务信息:")
    print("   - Web界面: http://127.0.0.1:8081")
    print("   - API接口: http://127.0.0.1:8081/api/v1/")
    print("   - 健康检查: http://127.0.0.1:8081/health")
    print("\n数据源信息:")
    print(f"   - 数据源数量: {len(data_service.data_fetcher.data_sources)}个")
    print(f"   - 监控交易对: {len(data_service.market_data)}个")
    print("   - 更新间隔: 30秒")
    print("\n交易信息:")
    print("   - 模式: 智能模拟交易")
    print("   - 支持: 做多做空双向交易")
    print(f"   - 杠杆: 1x - {trading_engine.leverage_limits[trading_engine.strategy_mode]}x")
    print("\n模块化架构:")
    print("   1. models.py - 数据模型定义")
    print("   2. data_fetcher.py - 多源数据获取")
    print("   3. trading_engine.py - 智能交易引擎")
    print("   4. data_service.py - 数据服务管理")
    print("   5. api_routes.py - RESTful API路由")
    print("   6. web_interface.py - Web监控界面")
    print("   7. main.py - 主程序入口")
    print("\n" + "="*80)
    print("开始运行智能交易系统...")
    print("="*80 + "\n")

    # 启动Flask应用
    try:
        # 监听所有IP地址，方便访问
        app.run(
            host='0.0.0.0',
            port=8888,
            debug=False,
            threaded=True,
            use_reloader=False
        )
    except KeyboardInterrupt:
        logger.info("\n收到停止信号，正在关闭系统...")
        if trading_engine and hasattr(trading_engine, 'stop_trading'):
            trading_engine.stop_trading()
        logger.info("系统已安全关闭")


if __name__ == '__main__':
    main()