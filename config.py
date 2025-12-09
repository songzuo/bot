"""
系统配置文件
"""

# 交易引擎配置
AUTO_START_TRADING = True  # 是否自动启动交易引擎
DEFAULT_STRATEGY_MODE = 'moderate'  # 默认策略模式: conservative, moderate, aggressive

# 数据服务配置
DATA_UPDATE_INTERVAL = 30  # 数据更新间隔（秒）
ENABLE_REAL_DATA_FETCH = True  # 是否启用真实数据获取

# 风险管理配置
MAX_POSITIONS = 8  # 最大同时持仓数量
MAX_LEVERAGE = 5   # 最大杠杆倍数
RISK_PER_TRADE = 0.02  # 单笔交易风险比例

# 系统配置
ENABLE_24H_AUTO_EXECUTION = True  # 是否启用24小时自动执行