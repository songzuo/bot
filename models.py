"""
数据模型模块
定义所有交易系统使用的数据结构和类
"""

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass
class RealMarketData:
    """真实市场数据结构"""
    symbol: str
    price: float
    change_24h: float
    volume_24h: float
    high_24h: float
    low_24h: float
    timestamp: float
    bid: float = 0.0
    ask: float = 0.0
    open_24h: float = 0.0
    base_volume: float = 0.0
    quote_volume: float = 0.0
    market_cap: float = 0.0
    circulating_supply: float = 0.0


@dataclass
class OHLCVData:
    """OHLCV历史数据结构"""
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class Position:
    """交易管理 - 仓位信息"""
    id: str
    symbol: str
    side: str  # 'long' or 'short'
    size: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float
    entry_time: float
    exit_time: Optional[float] = None
    status: str = 'open'  # 'open', 'closed'
    leverage: float = 1.0
    margin: float = 0.0


@dataclass
class TradeRecord:
    """交易管理 - 交易记录"""
    id: str
    symbol: str
    side: str
    type: str  # 'market', 'limit'
    size: float
    price: float
    fee: float
    timestamp: float
    status: str = 'filled'  # 'pending', 'filled', 'cancelled'
    order_id: str = ''


@dataclass
class AccountBalance:
    """交易管理 - 账户余额"""
    total_balance: float
    available_balance: float
    used_balance: float
    unrealized_pnl: float
    realized_pnl: float
    total_pnl: float
    margin_used: float
    margin_free: float
    currency: str = 'USDT'


@dataclass
class StrategyInfo:
    """策略管理 - 策略信息"""
    id: str
    name: str
    description: str
    file_path: str
    parameters: Dict
    is_active: bool = False
    created_time: float = 0.0
    last_modified: float = 0.0


@dataclass
class TradingPosition:
    """智能交易引擎 - 交易仓位信息"""
    symbol: str
    side: str  # 'long' | 'short'
    size: float
    entry_price: float
    current_price: float
    leverage: int
    unrealized_pnl: float
    realized_pnl: float = 0.0
    entry_time: float = 0.0
    exit_time: float = 0.0
    status: str = 'open'  # 'open' | 'closed'
    margin_used: float = 0.0
    liquidation_price: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0


@dataclass
class TradingSignal:
    """智能交易引擎 - 交易信号"""
    symbol: str
    signal_type: str  # 'long' | 'short' | 'close'
    confidence: float  # 0.0 - 1.0
    entry_price: float
    stop_loss: float
    take_profit: float
    leverage: int
    timestamp: float
    reason: str


@dataclass
class FundTransaction:
    """资金管理 - 资金变动记录"""
    id: str
    type: str  # 'deposit' | 'withdraw'
    amount: float
    balance_before: float
    balance_after: float
    timestamp: float
    note: str = ''
    status: str = 'completed'  # 'pending' | 'completed' | 'failed'


# 工具函数：将数据类转换为字典
def dataclass_to_dict(obj) -> Dict:
    """将数据类对象转换为字典"""
    return asdict(obj)


# 工具函数：从字典创建数据类对象
def dict_to_dataclass(data_class, data_dict) -> object:
    """从字典创建数据类对象"""
    return data_class(**data_dict)
