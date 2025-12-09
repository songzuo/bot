#!/usr/bin/env python3
"""
历史数据采集服务 - 主应用入口
提供多来源数据采集、验证和RESTful API接口
"""

import logging
import sys
import signal
import os
import threading
from datetime import datetime
from typing import Optional, Dict, Any

from src.services.api_service import APIService
from src.services.web_service import create_web_service
from src.services.scheduler_service import get_scheduler_service
from src.core.exchange_manager import ExchangeManager
from src.core.data_source import DataSourceManager
from config import Config
# 导入价格获取器
from src.core.comprehensive_price_fetcher import get_comprehensive_price_fetcher

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('history_service.log')
    ]
)

logger = logging.getLogger('history_service')


class HistoryService:
    """
    历史数据服务主类
    """
    
    def __init__(self):
        # 加载配置
        self.config = Config()
        
        # 服务状态
        self.running = False
        self.price_fetcher = None
        self.data_source_manager = None
        
        # 注册信号处理
        self._register_signals()
        
        # 初始化数据源管理器
        self._initialize_data_source_manager()
        
        # 初始化价格获取器
        self._initialize_price_fetcher()
        
        # 初始化API服务
        # 创建一个正确的包装器类，它既有config属性又有fetch_ohlcv方法，还能直接访问配置属性
        class ExchangeManagerWrapper:
            def __init__(self, config, service=None):
                # 保留config属性用于DataProcessor访问
                self.config = config
                self.service = service
                # 组合ExchangeManager来提供fetch_ohlcv方法，并传入数据源管理器
                self._exchange_manager = ExchangeManager(config, data_source_manager=service.data_source_manager if service else None)
                # 复制ExchangeManager的fetch_ohlcv方法到wrapper
                self.fetch_ohlcv = self._exchange_manager.fetch_ohlcv
                self.fetch_ohlcv_fallback = self._exchange_manager.fetch_ohlcv
            
            # 魔术方法，当访问不存在的属性时转发到config对象
            def __getattr__(self, name):
                # 尝试从config对象获取属性
                if hasattr(self.config, name):
                    return getattr(self.config, name)
                # 如果config也没有该属性，抛出AttributeError
                raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
        
        exchange_wrapper = ExchangeManagerWrapper(self.config, service=self)
        self.api_service = APIService(exchange_wrapper, self)
        
        # 初始化Web服务
        self.web_service = create_web_service()
        
        # 初始化定时任务服务
        self.scheduler_service = get_scheduler_service(self.config)
        # 设置API服务引用，让定时任务能够注册到running_tasks中
        self.scheduler_service.set_api_service(self.api_service)
    
    def _register_signals(self):
        """
        注册信号处理器
        """
        # 处理中断信号
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
    
    def _handle_shutdown(self, signum, frame):
        """
        处理关闭信号
        """
        logger.info(f"收到关闭信号 {signum}，正在优雅关闭服务...")
        self.stop()
    
    def _ensure_directories(self):
        """
        确保必要的目录存在
        """
        try:
            # 确保数据目录存在
            if not os.path.exists(self.config.DATA_DIR):
                os.makedirs(self.config.DATA_DIR)
                logger.info(f"创建数据目录: {self.config.DATA_DIR}")
            
            # 确保各交易所数据子目录存在
            for exchange in self.config.EXCHANGES.values():
                exchange_dir = os.path.join(self.config.DATA_DIR, exchange.get('name', 'default'))
                if not os.path.exists(exchange_dir):
                    os.makedirs(exchange_dir)
                    logger.info(f"创建交易所数据目录: {exchange_dir}")
            
            return True
            
        except Exception as e:
            logger.error(f"创建目录失败: {str(e)}")
            return False
    
    def _initialize_data_source_manager(self):
        """
        初始化数据源管理器
        """
        try:
            logger.info("正在初始化数据源管理器...")
            self.data_source_manager = DataSourceManager(self.config)
            logger.info("数据源管理器初始化成功！")
        except Exception as e:
            logger.error(f"初始化数据源管理器时出错: {str(e)}")
            self.data_source_manager = None
    
    def _initialize_price_fetcher(self):
        """
        初始化价格获取器
        """
        try:
            logger.info("正在初始化价格获取器...")
            # 创建价格获取器配置
            price_fetcher_config = {
                'max_retries': getattr(self.config, 'MAX_RETRIES', 3),
                'retry_delay': getattr(self.config, 'RETRY_DELAY', 2),
                'timeout': getattr(self.config, 'TIMEOUT', 10),
                'validation': {
                    'price_deviation_threshold': getattr(self.config, 'PRICE_DEVIATION_THRESHOLD', 0.05),
                    'min_valid_sources': getattr(self.config, 'MIN_VALID_SOURCES', 2),
                    'consensus_threshold': getattr(self.config, 'CONSENSUS_THRESHOLD', 0.7)
                },
                'use_cached_prices': getattr(self.config, 'USE_CACHED_PRICES', True)
            }
            
            # 获取价格获取器实例
            self.price_fetcher = get_comprehensive_price_fetcher(price_fetcher_config)
            logger.info("价格获取器初始化成功！")
        except Exception as e:
            logger.error(f"初始化价格获取器时出错: {str(e)}")
            # 即使价格获取器初始化失败，服务也可以继续运行
            self.price_fetcher = None
    
    def get_currency_price(self, symbol: str, days: int = 1, region: Optional[str] = None) -> Dict[str, Any]:
        """
        获取指定币种的价格
        
        Args:
            symbol: 交易对符号，如 'BTC/USDT'
            days: 获取多少天的数据
            region: 地区，可选值: 'global', 'china', None(使用所有数据源)
            
        Returns:
            包含价格信息的字典
        """
        if not self.price_fetcher:
            return {
                'success': False,
                'error': '价格获取器未初始化',
                'symbol': symbol
            }
        
        try:
            logger.info(f"获取 {symbol} 价格数据，天数: {days}，地区: {region}")
            
            # 使用区域化价格获取方法
            result = self.price_fetcher.get_consensus_price_with_regional_focus(
                symbol=symbol,
                days=days,
                region=region
            )
            
            return result
        except Exception as e:
            logger.error(f"获取 {symbol} 价格时出错: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'symbol': symbol
            }
    
    def start(self):
        """
        启动服务
        """
        logger.info("=== 历史数据采集服务启动 ===")
        
        # 确保必要的目录存在
        if not self._ensure_directories():
            logger.error("初始化目录失败，服务无法启动")
            return False
        
        # 打印启动信息
        logger.info(f"服务版本: 1.0.0")
        logger.info(f"API地址: http://{self.config.API_HOST}:{self.config.API_PORT}")
        logger.info(f"Web界面地址: http://0.0.0.0:8080")
        logger.info(f"数据目录: {self.config.DATA_DIR}")
        logger.info(f"默认交易所: {self.config.DEFAULT_EXCHANGE}")
        
        try:
            # 设置运行标志
            self.running = True
            
            # 在独立线程中启动Web服务
            web_thread = threading.Thread(target=self._start_web_service, daemon=True)
            web_thread.start()
            logger.info("Web服务线程已启动")
            
            # 在独立线程中启动API服务
            api_thread = threading.Thread(target=self._start_api_service, daemon=True)
            api_thread.start()
            logger.info("API服务线程已启动")
            
            # 启动定时任务服务
            if self.scheduler_service.start():
                logger.info("定时任务服务已启动，开始自动采集数据")
            else:
                logger.error("定时任务服务启动失败")
            
            # 主线程等待信号（跨平台兼容方式）
            logger.info("所有服务已启动，等待关闭信号...")
            try:
                # 在Windows上使用sleep循环作为替代
                while self.running:
                    import time
                    time.sleep(1)  # 每秒检查一次running状态
            except KeyboardInterrupt:
                logger.info("用户通过Ctrl+C中断服务")
                
        except KeyboardInterrupt:
            logger.info("用户中断服务")
        except Exception as e:
            logger.error(f"服务运行出错: {str(e)}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            self.stop()
        
        return True
    
    def _start_web_service(self):
        """
        在独立线程中启动Web服务
        """
        try:
            self.web_service.start(host='0.0.0.0', port=8080)
        except Exception as e:
            logger.error(f"Web服务运行出错: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def _start_api_service(self):
        """
        在独立线程中启动API服务
        """
        try:
            self.api_service.run()
        except Exception as e:
            logger.error(f"API服务运行出错: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def stop(self):
        """
        停止服务
        """
        if not self.running:
            return
        
        logger.info("正在关闭服务...")
        
        try:
            # 关闭定时任务服务
            if hasattr(self, 'scheduler_service'):
                self.scheduler_service.stop()
                logger.info("定时任务服务已关闭")
            
            # 关闭Web服务
            if hasattr(self, 'web_service'):
                self.web_service.stop()
                logger.info("Web服务已关闭")
            
            # 关闭API服务（不需要显式shutdown，线程会自然结束）
            logger.info("API服务正在关闭...")
                
        except Exception as e:
            logger.error(f"关闭服务时出错: {str(e)}")
        
        self.running = False
        logger.info("=== 历史数据采集服务已关闭 ===")


def main():
    """
    主函数
    """
    print("开始启动历史数据服务...")
    try:
        # 创建并启动服务
        print("创建HistoryService实例...")
        service = HistoryService()
        print("调用service.start()方法...")
        success = service.start()
        
        print(f"服务启动结果: {success}")
        if not success:
            print("服务启动失败，退出程序")
            sys.exit(1)
            
    except Exception as e:
        print(f"程序崩溃: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(2)


if __name__ == '__main__':
    main()