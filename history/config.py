import os
from datetime import timedelta

# 基础配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
STATIC_DIR = os.path.join(BASE_DIR, 'static')
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')


class Config:
    """
    配置类，用于集中管理所有配置项
    """
    def __init__(self):
        # 基础配置
        self.BASE_DIR = BASE_DIR
        self.DATA_DIR = DATA_DIR
        self.STATIC_DIR = STATIC_DIR
        self.TEMPLATES_DIR = TEMPLATES_DIR
        self.DEBUG = False  # 调试模式
        
        # 数据库配置
        self.DB_PATH = os.path.join(DATA_DIR, 'market_data.db')
        
        # API配置
        self.API_HOST = '0.0.0.0'
        self.API_PORT = 8081
        self.API_THREAD_POOL_SIZE = 4  # API线程池大小
        
        # Web服务配置
        self.WEB_HOST = '0.0.0.0'
        self.WEB_PORT = 8080
        
        # 数据采集配置
        self.SUPPORTED_PAIRS = [
    'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'XRP/USDT',
        'ADA/USDT', 'AVAX/USDT', 'DOGE/USDT', 'DOT/USDT', 'LINK/USDT',
        'TRX/USDT', 'MATIC/USDT', 'LTC/USDT', 'BCH/USDT', 'ALGO/USDT',
        
        # 二层解决方案
        'ARB/USDT', 'OP/USDT', 'METIS/USDT', 'ZKS/USDT', 'IMX/USDT',
        'SNX/USDT', 'LRC/USDT', 'POLYX/USDT',
        
        # DeFi代币
        'UNI/USDT', 'AAVE/USDT', 'MKR/USDT', 'COMP/USDT', 'CRV/USDT',
        'SUSHI/USDT', 'CAKE/USDT', '1INCH/USDT', 'DYDX/USDT', 'BAL/USDT',
        
        # 存储项目
        'FIL/USDT', 'AR/USDT', 'HNT/USDT',
        
        # 跨链项目
        'ATOM/USDT', 'AXS/USDT', 'FTT/USDT', 'THETA/USDT', 'HBAR/USDT',
        'NEO/USDT', 'XTZ/USDT', 'XLM/USDT',
        
        # 隐私币
        'XMR/USDT', 'DASH/USDT', 'ZEC/USDT',
        
        # AI和数据项目
        'FET/USDT', 'OCEAN/USDT', 'AGIX/USDT', 'RNDR/USDT',
        
        # 稳定币
        'USDC/USDT', 'DAI/USDT', 'BUSD/USDT', 'USDT/USDT',
        
        # 中国相关币种
        'CFX/USDT', 'ICP/USDT', 'ONT/USDT', 'QTUM/USDT', 'NKN/USDT',
        'CELR/USDT', 'LUNA/USDT', 'KAVA/USDT',
        
        # 新兴币种
        'APT/USDT', 'SEI/USDT', 'STRK/USDT', 'SUI/USDT', 'INJ/USDT',
        'PYTH/USDT', 'JTO/USDT', 'PENDLE/USDT'
    ]
        self.TIMEFRAMES = ['1m', '5m', '15m', '1h', '4h', '1d']
        self.DEFAULT_TIMEFRAME = '5m'
        
        # 增量更新配置
        self.INCREMENTAL_UPDATE_INTERVAL = timedelta(minutes=30)
        self.INCREMENTAL_UPDATE_ENABLED = True  # 启用增量更新
        self.INCREMENTAL_UPDATE_RETRY_COUNT = 3  # 增量更新失败重试次数
        
        # 数据采集时间范围配置
        self.DEFAULT_HOURLY_COLLECTION_DAYS = 3  # 默认小时级别数据采集天数（2-5天）
        self.DEFAULT_DAILY_COLLECTION_DAYS = 40  # 默认日线级别数据采集天数（30-50天）
        
        # 批量采集配置
        self.MAX_BATCH_PAIRS = 20  # 单次批量采集的最大交易对数量
        self.BATCH_COLLECTION_TIMEOUT = timedelta(hours=2)  # 批量采集超时时间
        
        # 并行下载配置
        self.MAX_WORKERS = 3  # 最大并发线程数，设置为3以支持2-3个线程同时采集
        self.BATCH_SIZE = 3  # 批量处理大小，与线程数匹配
        
        # 资源限制
        self.MAX_MEMORY_USAGE_MB = 256
        self.MAX_DB_CONNECTIONS = 5
        
        # 数据验证配置
        self.VALIDATION_THRESHOLD = 0.05  # 价格偏差阈值
        self.MIN_DATA_POINTS = 100  # 最小数据点数量
        self.MAX_GAP_SECONDS = 3600  # 数据时间间隔最大允许秒数
        self.MAX_PRICE_JUMP_PERCENT = 0.2  # 价格跳跃最大允许百分比（20%）
        self.MIN_VOLUME = 0  # 最小成交量阈值
        
        # 日志配置
        self.LOG_LEVEL = 'INFO'
        self.LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        self.LOG_FILE = os.path.join(DATA_DIR, 'history_service.log')
        
        # 数据源配置
        self.PRIMARY_EXCHANGE = 'binance'
        self.FALLBACK_EXCHANGES = ['kucoin', 'gateio']
        self.EXCHANGES = {
            'binance': {'name': 'binance', 'priority': 1},
            'kucoin': {'name': 'kucoin', 'priority': 2},
            'gateio': {'name': 'gateio', 'priority': 3}
        }
        self.DEFAULT_EXCHANGE = 'binance'
        self.PREFER_AGGREGATORS = True
        self.EXCHANGE_FALLBACK_ENABLED = False
        self.SCHEDULER_INTERVAL = 300
        
        # 缓存配置
        self.CACHE_TTL = timedelta(minutes=10)
        self.MAX_CACHE_SIZE = 100
        
        # 价格获取器配置
        self.MAX_RETRIES = 3  # 最大重试次数
        self.RETRY_DELAY = 2  # 重试延迟（秒）
        self.TIMEOUT = 10  # 请求超时时间（秒）
        
        # 价格验证配置
        self.PRICE_DEVIATION_THRESHOLD = 0.05  # 价格偏差阈值（5%）
        self.MIN_VALID_SOURCES = 2  # 最少有效数据源数量
        self.CONSENSUS_THRESHOLD = 0.7  # 共识阈值（70%）
        self.USE_CACHED_PRICES = True  # 是否使用缓存的价格数据
        
        # Web界面配置
        self.WEB_ENABLED = True  # 启用Web界面
        self.WEB_REFRESH_INTERVAL = 5  # Web界面自动刷新间隔（秒）
        self.WEB_MAX_TASKS_DISPLAY = 50  # Web界面最大显示任务数
        
        # 扩展的币种支持配置
        self.ENABLE_DYNAMIC_PAIRS_FETCH = True  # 是否启用动态获取交易对
        self.MAX_SUPPORTED_PAIRS = 500  # 最大支持的交易对数量
        self.DEFAULT_QUOTE_CURRENCIES = ['USDT', 'USD', 'BTC', 'ETH']  # 默认的计价货币
        
        # 交易对数量预设选项
        self.AVAILABLE_PAIRS_COUNTS = [10, 20, 50, 100, 200]  # 可选的交易对数量预设
        self.DEFAULT_PAIRS_COUNT = 5  # 默认交易对数量（从SUPPORTED_PAIRS列表中选取前N个）

        ck = os.environ.get('COINGECKO_API_KEY', '')
        cc = os.environ.get('CRYPTOCOMPARE_API_KEY', '')
        self.aggregators = {
            'coingecko': {
                'enabled': True,
                'timeout': 20,
                'api_key': ck
            },
            'cryptocompare': {
                'enabled': True,
                'timeout': 20,
                'api_key': cc
            }
        }
        self.exchanges = {
            'default_exchanges': []
        }
        self.web_scraper = {
            'enabled': False
        }