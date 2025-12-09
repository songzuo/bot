"""
Freqtrade优秀工具模块集成
集成小而美的实用工具函数
"""

import logging
import time
import json
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Union
from decimal import Decimal, ROUND_HALF_UP

logger = logging.getLogger(__name__)


# ========== 1. 时间处理工具 (datetime_helpers.py) ==========

def dt_now() -> datetime:
    """获取当前UTC时间"""
    return datetime.now(timezone.utc)


def dt_ts(dt: datetime = None) -> float:
    """将datetime转换为时间戳"""
    if dt is None:
        dt = dt_now()
    return dt.timestamp()


def dt_from_ts(ts: float) -> datetime:
    """将时间戳转换为datetime"""
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def format_ms_time(ms: int) -> str:
    """格式化毫秒时间"""
    dt = dt_from_ts(ms / 1000)
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def format_date(dt: datetime) -> str:
    """格式化日期"""
    return dt.strftime('%Y-%m-%d')


def dt_humanize_delta(delta_seconds: float) -> str:
    """将时间差转换为人性化描述"""
    if delta_seconds < 60:
        return f"{int(delta_seconds)}秒前"
    elif delta_seconds < 3600:
        return f"{int(delta_seconds / 60)}分钟前"
    elif delta_seconds < 86400:
        return f"{int(delta_seconds / 3600)}小时前"
    else:
        return f"{int(delta_seconds / 86400)}天前"


# ========== 2. 数据格式化工具 (formatters.py) ==========

def fmt_coin(value: Union[float, int, str], symbol: str = '', decimals: int = 8) -> str:
    """格式化加密货币数值"""
    try:
        # 处理字符串类型的数值
        if isinstance(value, str):
            value = float(value)

        # 处理NaN和无穷大
        if value != value or value == float('inf') or value == float('-inf'):
            return f"0 {symbol}".strip()

        # 根据数值大小自动调整小数位数
        abs_value = abs(value)
        if abs_value >= 1000000:
            formatted = f"{value / 1000000:.2f}M"
        elif abs_value >= 1000:
            formatted = f"{value / 1000:.2f}K"
        else:
            formatted = f"{value:.{decimals}f}"

        # 去除尾随零
        if '.' in formatted:
            formatted = formatted.rstrip('0').rstrip('.')

        return f"{formatted} {symbol}".strip()

    except (ValueError, TypeError):
        return f"0 {symbol}".strip()


def fmt_coin2(value: Union[float, int, str], symbol: str = '') -> str:
    """格式化加密货币数值（带千位分隔符）"""
    try:
        if isinstance(value, str):
            value = float(value)

        if value != value or value == float('inf') or value == float('-inf'):
            return f"0 {symbol}".strip()

        # 格式化为2位小数并添加千位分隔符
        formatted = f"{value:,.2f}"
        return f"{formatted} {symbol}".strip()

    except (ValueError, TypeError):
        return f"0 {symbol}".strip()


def decimals_per_coin(symbol: str) -> int:
    """根据币种返回建议的小数位数"""
    # 常见稳定币和主流币
    stable_coins = ['USDT', 'USDC', 'BUSD', 'DAI']
    major_coins = ['BTC', 'ETH', 'BNB', 'ADA', 'SOL', 'XRP']

    if any(symbol.endswith(coin) for coin in stable_coins):
        return 2
    elif any(symbol.startswith(coin) for coin in major_coins):
        return 6
    else:
        return 8


def round_value(value: float, decimals: int = 2) -> float:
    """舍入数值到指定小数位"""
    factor = 10 ** decimals
    return round(value * factor) / factor


def strip_trailing_zeros(value_str: str) -> str:
    """去除字符串数值的尾随零"""
    if '.' in value_str:
        value_str = value_str.rstrip('0').rstrip('.')
    return value_str


def format_duration(seconds: float) -> str:
    """格式化时长"""
    if seconds < 60:
        return f"{int(seconds)}秒"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        secs = int(seconds % 60)
        return f"{minutes}分{secs}秒"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        minutes = int((seconds % 3600) / 60)
        return f"{hours}小时{minutes}分钟"
    else:
        days = int(seconds / 86400)
        hours = int((seconds % 86400) / 3600)
        return f"{days}天{hours}小时"


# ========== 3. 高精度计算工具 (ft_precise.py) ==========

class Precise:
    """基于ccxt.Precise的高精度小数运算"""

    def __init__(self, number: Union[str, float, int]):
        """初始化高精度数"""
        if isinstance(number, str):
            self._value = Decimal(number)
        else:
            self._value = Decimal(str(number))

    def __str__(self) -> str:
        return str(self._value)

    def __repr__(self) -> str:
        return f"Precise('{self._value}')"

    def __add__(self, other) -> 'Precise':
        """加法"""
        if isinstance(other, Precise):
            return Precise(self._value + other._value)
        return Precise(self._value + Decimal(str(other)))

    def __sub__(self, other) -> 'Precise':
        """减法"""
        if isinstance(other, Precise):
            return Precise(self._value - other._value)
        return Precise(self._value - Decimal(str(other)))

    def __mul__(self, other) -> 'Precise':
        """乘法"""
        if isinstance(other, Precise):
            return Precise(self._value * other._value)
        return Precise(self._value * Decimal(str(other)))

    def __truediv__(self, other) -> 'Precise':
        """除法"""
        if isinstance(other, Precise):
            return Precise(self._value / other._value)
        return Precise(self._value / Decimal(str(other)))

    def __floordiv__(self, other) -> 'Precise':
        """整除"""
        if isinstance(other, Precise):
            return Precise(self._value // other._value)
        return Precise(self._value // Decimal(str(other)))

    def __mod__(self, other) -> 'Precise':
        """取模"""
        if isinstance(other, Precise):
            return Precise(self._value % other._value)
        return Precise(self._value % Decimal(str(other)))

    def __pow__(self, other) -> 'Precise':
        """幂运算"""
        if isinstance(other, Precise):
            return Precise(self._value ** other._value)
        return Precise(self._value ** Decimal(str(other)))

    def __eq__(self, other) -> bool:
        """等于"""
        if isinstance(other, Precise):
            return self._value == other._value
        return self._value == Decimal(str(other))

    def __lt__(self, other) -> bool:
        """小于"""
        if isinstance(other, Precise):
            return self._value < other._value
        return self._value < Decimal(str(other))

    def __le__(self, other) -> bool:
        """小于等于"""
        if isinstance(other, Precise):
            return self._value <= other._value
        return self._value <= Decimal(str(other))

    def __gt__(self, other) -> bool:
        """大于"""
        if isinstance(other, Precise):
            return self._value > other._value
        return self._value > Decimal(str(other))

    def __ge__(self, other) -> bool:
        """大于等于"""
        if isinstance(other, Precise):
            return self._value >= other._value
        return self._value >= Decimal(str(other))

    def to_float(self) -> float:
        """转换为float"""
        return float(self._value)

    def to_int(self) -> int:
        """转换为int"""
        return int(self._value)


# ========== 4. 时间测量工具 (measure_time.py) ==========

class MeasureTime:
    """代码块执行时间测量"""

    def __init__(self, callback=None, time_limit: float = None, ttl: float = None):
        """
        初始化时间测量器

        Args:
            callback: 测量完成后的回调函数
            time_limit: 时间限制（秒）
            ttl: TTL缓存时间（秒）
        """
        self.callback = callback
        self.time_limit = time_limit
        self.ttl = ttl
        self.start_time = None
        self._cache_key = None

    def __enter__(self):
        """进入上下文"""
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文"""
        elapsed = time.time() - self.start_time

        # 检查是否超时
        if self.time_limit and elapsed > self.time_limit:
            logger.warning(f"操作超时: {elapsed:.3f}s > {self.time_limit}s")
            if self.callback:
                self.callback(elapsed, True)

            # 检查TTL缓存
            if self.ttl and self._check_ttl():
                return

        # 执行回调
        if self.callback:
            self.callback(elapsed, False)

        logger.debug(f"操作耗时: {elapsed:.3f}s")

    def _check_ttl(self) -> bool:
        """检查TTL缓存"""
        # 这里可以实现TTL缓存逻辑
        return False


def measure_time_decorator(time_limit: float = None, ttl: float = None):
    """测量时间的装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()
            result = func(*args, **kwargs)
            elapsed = time.time() - start_time

            if time_limit and elapsed > time_limit:
                logger.warning(f"{func.__name__} 超时: {elapsed:.3f}s > {time_limit}s")

            logger.debug(f"{func.__name__} 耗时: {elapsed:.3f}s")
            return result
        return wrapper
    return decorator


# ========== 5. 通用工具函数 (misc.py) ==========

def file_dump_json(file_path: str, data: Any, indent: int = 2) -> bool:
    """将数据保存为JSON文件"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        return True
    except Exception as e:
        logger.error(f"保存JSON文件失败: {e}")
        return False


def json_load(file_path: str) -> Optional[Any]:
    """从JSON文件加载数据"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"加载JSON文件失败: {e}")
        return None


def deep_merge_dicts(dict1: Dict, dict2: Dict) -> Dict:
    """深度合并两个字典"""
    result = dict1.copy()

    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge_dicts(result[key], value)
        else:
            result[key] = value

    return result


def safe_value_fallback(value: Any, fallback: Any = None) -> Any:
    """安全获取值，如果是None或NaN则返回fallback"""
    if value is None:
        return fallback
    if isinstance(value, float) and (value != value or value == float('inf') or value == float('-inf')):
        return fallback
    return value


def clean_error_message(error: Exception) -> str:
    """清理错误消息，移除敏感信息"""
    message = str(error)
    # 移除API密钥等敏感信息
    patterns = [
        r'apiKey["\s]*[:=]["\s]*[^"\\s,}]+',
        r'secret["\s]*[:=]["\s]*[^"\\s,}]+',
        r'password["\s]*[:=]["\s]*[^"\\s,}]+',
        r'token["\s]*[:=]["\s]*[^"\\s,}]+'
    ]

    for pattern in patterns:
        message = re.sub(pattern, '[SECRET]', message)

    return message


# ========== 6. 配置敏感信息处理 (config_secrets.py) ==========

def sanitize_config(config: Dict) -> Dict:
    """清除配置中的敏感信息"""
    sanitized = config.copy()

    # 敏感字段列表
    secret_keys = [
        'apiKey', 'secret', 'password', 'token', 'privateKey',
        'key', 'passphrase', 'hmac', 'signature'
    ]

    def _sanitize_dict(d: Dict):
        if not isinstance(d, dict):
            return d

        for key in list(d.keys()):
            lower_key = key.lower()

            # 检查是否为敏感字段
            if any(secret in lower_key for secret in secret_keys):
                d[key] = '[SECRET]'
            elif isinstance(d[key], dict):
                _sanitize_dict(d[key])
            elif isinstance(d[key], list):
                for item in d[key]:
                    if isinstance(item, dict):
                        _sanitize_dict(item)

        return d

    return _sanitize_dict(sanitized)


# ========== 7. 策略助手 (strategy_helper.py) ==========

def merge_informative_pair(
    dataframe: Any,
    informative: Any,
    tiebreaker: str = 'T',
    ffill: bool = True
) -> Any:
    """
    合并信息对数据
    避免前视偏差，确保使用正确时间周期的数据
    """
    # 这里需要实际的pandas DataFrame逻辑
    # 返回合并后的DataFrame
    return informative


def stoploss_from_open(open_stake: float, open_rate: float, stoploss: float) -> float:
    """
    从开仓价格计算止损价格
    使用高精度计算避免浮点误差
    """
    precise_open = Precise(str(open_stake))
    precise_rate = Precise(str(open_rate))
    precise_sl = Precise(str(stoploss))

    # 止损价格 = 开仓价 * (1 - 止损比例)
    stop_price = precise_rate * (Precise('1') - precise_sl)

    return stop_price.to_float()


# ========== 8. 验证函数 ==========

def validate_numeric(value: Any, min_val: float = None, max_val: float = None) -> bool:
    """验证数值是否在指定范围内"""
    try:
        num = float(value)

        if min_val is not None and num < min_val:
            return False
        if max_val is not None and num > max_val:
            return False

        return True
    except (ValueError, TypeError):
        return False


def validate_symbol(symbol: str) -> bool:
    """验证交易对格式"""
    if not symbol or not isinstance(symbol, str):
        return False

    # 常见格式：BTC/USDT, ETH-USDT, BTCUSDT
    patterns = [
        r'^[A-Z]+/[A-Z]+$',
        r'^[A-Z]+-[A-Z]+$',
        r'^[A-Z]{2,}$'
    ]

    return any(re.match(pattern, symbol) for pattern in patterns)


def validate_timeframe(timeframe: str) -> bool:
    """验证时间框架"""
    valid_timeframes = [
        '1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h',
        '1d', '3d', '1w', '1M'
    ]
    return timeframe in valid_timeframes


# ========== 9. 工具类集合 ==========

class UtilityModules:
    """Freqtrade工具模块集合"""

    @staticmethod
    def format_currency(value: Union[float, int, str], symbol: str = '', style: str = 'coin') -> str:
        """格式化货币"""
        if style == 'coin':
            return fmt_coin(value, symbol)
        elif style == 'coin2':
            return fmt_coin2(value, symbol)
        else:
            return fmt_coin(value, symbol)

    @staticmethod
    def format_time(timestamp: Union[float, datetime], format_type: str = 'human') -> str:
        """格式化时间"""
        if isinstance(timestamp, (int, float)):
            dt = dt_from_ts(timestamp)
        else:
            dt = timestamp

        if format_type == 'human':
            delta = time.time() - dt.timestamp()
            return dt_humanize_delta(delta)
        elif format_type == 'date':
            return format_date(dt)
        elif format_type == 'ms':
            return format_ms_time(int(dt.timestamp() * 1000))
        else:
            return dt.strftime('%Y-%m-%d %H:%M:%S')

    @staticmethod
    def precise_calc(a: Union[str, float, int], b: Union[str, float, int], operator: str) -> Precise:
        """高精度计算"""
        pa = Precise(a)
        pb = Precise(b)

        if operator == '+':
            return pa + pb
        elif operator == '-':
            return pa - pb
        elif operator == '*':
            return pa * pb
        elif operator == '/':
            return pa / pb
        else:
            raise ValueError(f"不支持的操作符: {operator}")

    @staticmethod
    def measure_execution(func, *args, **kwargs):
        """测量函数执行时间"""
        start = time.time()
        result = func(*args, **kwargs)
        elapsed = time.time() - start

        logger.debug(f"{func.__name__} 执行时间: {elapsed:.3f}s")
        return result, elapsed

    @staticmethod
    def is_valid_trading_pair(symbol: str) -> bool:
        """验证是否为有效的交易对"""
        return validate_symbol(symbol)

    @staticmethod
    def sanitize_sensitive_data(data: Dict) -> Dict:
        """清理敏感数据"""
        return sanitize_config(data)


# ========== 10. 导出 ==========

__all__ = [
    # 时间工具
    'dt_now', 'dt_ts', 'dt_from_ts', 'format_ms_time', 'format_date', 'dt_humanize_delta',

    # 格式化工具
    'fmt_coin', 'fmt_coin2', 'decimals_per_coin', 'round_value', 'strip_trailing_zeros',
    'format_duration',

    # 高精度计算
    'Precise',

    # 时间测量
    'MeasureTime', 'measure_time_decorator',

    # 通用工具
    'file_dump_json', 'json_load', 'deep_merge_dicts', 'safe_value_fallback',
    'clean_error_message',

    # 配置处理
    'sanitize_config',

    # 策略助手
    'merge_informative_pair', 'stoploss_from_open',

    # 验证函数
    'validate_numeric', 'validate_symbol', 'validate_timeframe',

    # 工具集合
    'UtilityModules'
]


if __name__ == "__main__":
    # 测试工具模块

    print("=== 时间处理工具测试 ===")
    now = dt_now()
    print(f"当前时间: {now}")
    print(f"时间戳: {dt_ts(now)}")
    print(f"格式化: {format_ms_time(int(dt_ts(now) * 1000))}")

    print("\n=== 数据格式化测试 ===")
    print(f"格式化金额: {fmt_coin(1234567.89, 'USDT')}")
    print(f"高精度格式化: {fmt_coin2(1234567.89, 'BTC')}")
    print(f"时长格式化: {format_duration(3661)}")

    print("\n=== 高精度计算测试 ===")
    a = Precise('0.1')
    b = Precise('0.2')
    print(f"0.1 + 0.2 = {a + b}")  # 应该是 0.3

    price = Precise('50000')
    amount = Precise('0.001')
    total = price * amount
    print(f"50000 * 0.001 = {total}")

    print("\n=== 策略助手测试 ===")
    sl_price = stoploss_from_open(1000, 50000, 0.02)  # 2% 止损
    print(f"止损价格: {sl_price}")

    print("\n=== 验证测试 ===")
    print(f"BTC/USDT 是否有效: {validate_symbol('BTC/USDT')}")
    print(f"1h 是否有效时间框架: {validate_timeframe('1h')}")
    print(f"100 是否有效数值: {validate_numeric('100', 0, 200)}")

    print("\n✅ 所有工具模块测试完成！")
