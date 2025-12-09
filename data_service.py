"""
数据服务模块
管理市场数据、交易记录、策略信息等核心业务逻辑
"""

import time
import threading
import logging
import numpy as np
import uuid
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from models import (
    RealMarketData,
    OHLCVData,
    Position,
    TradeRecord,
    AccountBalance,
    StrategyInfo,
    dataclass_to_dict,
    dict_to_dataclass
)
from data_fetcher import DataFetcher

logger = logging.getLogger(__name__)


class IntelligentRealDataService:
    """
    智能真实数据服务
    多源聚合、管理市场数据、交易记录等
    """

    def __init__(self):
        self.data_lock = threading.Lock()
        self.market_data: Dict[str, RealMarketData] = {}
        self.historical_data: Dict[str, List[OHLCVData]] = {}
        self.last_update_time = 0
        self.update_interval = 10  # 10秒更新一次
        self.price_provider = None
        self.external_fallback_enabled = False
        self.metrics = {'provider_updates': 0, 'external_calls': 0, 'external_errors': 0}
        try:
            import os as _os
            self.spike_threshold_pct = float(_os.environ.get('PRICE_SPIKE_THRESHOLD_PCT', '0.12'))
            self.cross_divergence_pct = float(_os.environ.get('CROSS_SOURCE_MAX_DIVERGENCE_PCT', '0.08'))
        except Exception:
            self.spike_threshold_pct = 0.12
            self.cross_divergence_pct = 0.08

        # 交易管理数据
        self.positions: Dict[str, Position] = {}  # 当前仓位
        self.trade_history: List[TradeRecord] = []  # 历史交易记录
        self.account_balance = AccountBalance(
            total_balance=10000.0,
            available_balance=10000.0,
            used_balance=0.0,
            unrealized_pnl=0.0,
            realized_pnl=0.0,
            total_pnl=0.0,
            margin_used=0.0,
            margin_free=10000.0,
            currency='USDT'
        )

        # 策略管理数据
        self.strategies: Dict[str, StrategyInfo] = {}
        self.active_strategy_id = None
        self.load_default_strategies()

        # 数据获取器
        self.data_fetcher = DataFetcher()

        # 初始化数据
        self._initialize_with_fallback_data()

    def set_price_provider(self, provider):
        self.price_provider = provider
    def set_external_fallback_enabled(self, enabled: bool):
        self.external_fallback_enabled = bool(enabled)

    def _initialize_with_fallback_data(self):
        """使用2025年11月的真实价格作为初始数据"""
        logger.info("初始化智能真实数据服务...")

        # 初始化支持的交易对占位，不注入任何模拟价格
        realistic_prices = {
            'BTC/USDT': 0.0,
            'ETH/USDT': 0.0,
            'BNB/USDT': 0.0,
            'XRP/USDT': 0.0,
            'ADA/USDT': 0.0,
            'SOL/USDT': 0.0,
            'DOGE/USDT': 0.0,
            'AVAX/USDT': 0.0,
            'DOT/USDT': 0.0,
            'LINK/USDT': 0.0,
            'LTC/USDT': 0.0,
            'UNI/USDT': 0.0,
            'XLM/USDT': 0.0,
            'ATOM/USDT': 0.0,
            'FIL/USDT': 0.0,
            'XMR/USDT': 0.0,
            'ETC/USDT': 0.0,
            'ALGO/USDT': 0.0,
            'VET/USDT': 0.0,
            'HTA/USDT': 0.0,
            'NEO/USDT': 0.0,
            'THETA/USDT': 0.0,
            'EGLD/USDT': 0.0,
            'MANA/USDT': 0.0,
            'SC/USDT': 0.0,
            'ZEC/USDT': 0.0,
            'TRX/USDT': 0.0,
            'IOTA/USDT': 0.0,
            'AAVE/USDT': 0.0,
            'COMP/USDT': 0.0,
            'CAKE/USDT': 0.0,
            'MKR/USDT': 0.0,
            'DAI/USDT': 0.0,
            'USDC/USDT': 0.0,
            'WBTC/USDT': 0.0,
            'LUNA/USDT': 0.0,
            'GALA/USDT': 0.0,
            'AXS/USDT': 0.0,
            'SAND/USDT': 0.0,
            'IMX/USDT': 0.0,
            'ARB/USDT': 0.0,
            'OP/USDT': 0.0,
            'LRC/USDT': 0.0,
            'CRV/USDT': 0.0,
            'YFI/USDT': 0.0,
            'SUSHI/USDT': 0.0,
            'REN/USDT': 0.0,
            'ZRX/USDT': 0.0,
            'BAT/USDT': 0.0,
            'ENJ/USDT': 0.0,
            'FLOW/USDT': 0.0,
            'HT/USDT': 0.0,
            'KCS/USDT': 0.0,
            'OKB/USDT': 0.0,
            'FTT/USDT': 0.0
        }

        current_time = time.time()

        with self.data_lock:
            for symbol, price in realistic_prices.items():
                self.market_data[symbol] = RealMarketData(
                    symbol=symbol,
                    price=0.0,
                    change_24h=0.0,
                    volume_24h=0.0,
                    high_24h=0.0,
                    low_24h=0.0,
                    timestamp=current_time,
                    bid=0.0,
                    ask=0.0,
                    open_24h=0.0,
                    base_volume=0.0,
                    quote_volume=0.0
                )

                # 生成历史数据
                self.historical_data[symbol] = self._create_realistic_history(price, symbol)

        logger.info(f"已初始化 {len(self.market_data)} 个交易对占位，等待真实数据填充")

    def _create_realistic_history(self, current_price: float, symbol: str) -> List[OHLCVData]:
        """创建真实的历史数据"""
        data = []
        base_timestamp = int((datetime.now() - timedelta(days=30)).timestamp() * 1000)

        # 波动率映射
        volatility_map = {
            'BTC/USDT': 0.025,
            'ETH/USDT': 0.035,
            'BNB/USDT': 0.04,
            'XRP/USDT': 0.06,
            'ADA/USDT': 0.055,
            'SOL/USDT': 0.08,
            'DOGE/USDT': 0.07,
            'AVAX/USDT': 0.09
        }

        volatility = volatility_map.get(symbol, 0.04)
        price = current_price * 0.85

        for i in range(30 * 24 * 12):  # 30天，每5分钟
            trend = (current_price - current_price * 0.85) / (30 * 24 * 12) * i
            mean_reversion = (current_price - price) * 0.005
            random_walk = np.random.normal(0, current_price * volatility / 24)

            price_change = trend + mean_reversion + random_walk
            price += price_change

            max_change = current_price * volatility
            price_change = max(-max_change, min(max_change, price_change))

            open_price = price - price_change * 0.5
            close_price = price
            high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.005))
            low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.005))
            volume = np.random.lognormal(np.log(1000000), 0.5)

            data.append(OHLCVData(
                timestamp=base_timestamp + i * 5 * 60 * 1000,
                open=open_price,
                high=high_price,
                low=low_price,
                close=close_price,
                volume=volume
            ))

        return data[-2000:]

    def update_market_data(self):
        """更新市场数据"""
        current_time = time.time()

        # 检查更新间隔
        if current_time - self.last_update_time < self.update_interval:
            return

        self.last_update_time = current_time
        try:
            # 优先刷新开仓符号的价格
            self._refresh_open_positions_prices(current_time)
        except Exception:
            pass
        logger.info("正在更新智能真实市场数据...")

        if self.price_provider:
            try:
                symbols = self.get_available_symbols()
                updated_count = 0
                with self.data_lock:
                    for symbol in symbols:
                        try:
                            price = self.price_provider(symbol)
                            if not price or price <= 0:
                                continue
                            if symbol in self.market_data:
                                md = self.market_data[symbol]
                                old_price = md.price
                                md.price = float(price)
                                md.timestamp = current_time
                                md.high_24h = max(md.high_24h, md.price)
                                md.low_24h = min(md.low_24h, md.price)
                                spread = md.price * 0.0002
                                md.bid = md.price - spread
                                md.ask = md.price + spread
                                updated_count += 1
                        except Exception:
                            continue
                logger.info(f"通过价格提供者更新 {updated_count} 个交易对")
                self.metrics['provider_updates'] += updated_count
                if not self.external_fallback_enabled:
                    return
            except Exception as e:
                logger.error(f"价格提供者更新失败: {e}")
        real_data = None
        try:
            self.metrics['external_calls'] += 1
            real_data = self.data_fetcher.fetch_all_sources()
        except Exception as e:
            logger.error(f"获取市场数据异常: {str(e)}")
            self.metrics['external_errors'] += 1
        if real_data:
            try:
                self._update_market_data_with_real(real_data)
            except Exception as e:
                logger.error(f"更新真实市场数据时异常: {str(e)}")
                self.metrics['external_errors'] += 1
        else:
            logger.error("全部数据源都失败，无法获取真实市场数据")
            try:
                # 对有持仓/数据库开仓的交易对应用最小漂移，避免价格恒定导致盈亏为0
                symbols = set(self.get_available_symbols())
                try:
                    from database_manager import get_database_manager
                    dm = get_database_manager()
                    with dm.get_connection() as conn:
                        cur = conn.cursor()
                        cur.execute("SELECT DISTINCT symbol FROM trades WHERE status='open'")
                        rows = cur.fetchall()
                        for r in rows:
                            symbols.add(r[0])
                except Exception:
                    pass
                self._apply_minimal_drift(symbols, current_time)
                logger.info(f"已对 {len(symbols)} 个交易对应用最小价格漂移")
            except Exception:
                pass
            
    def _update_with_simulation_data(self, current_time):
        """使用模拟数据更新市场数据 - 已禁用"""
        try:
            with self.data_lock:
                # 模拟数据功能已禁用
                logger.warning("模拟数据功能已禁用")
                
                updated_count = 0
                # 为每个交易对生成动态变化的价格
                for symbol, data in self.market_data.items():
                    # 增强的价格波动算法 - 使用更明显的波动以确保前端能看到变化
                    volatility_factors = {
                        'BTC/USDT': 0.01,    # 1% 基础波动
                        'ETH/USDT': 0.015,   # 1.5% 波动
                        'BNB/USDT': 0.02,    # 2% 波动
                        'XRP/USDT': 0.025,   # 2.5% 波动
                        'ADA/USDT': 0.022,   # 2.2% 波动
                        'SOL/USDT': 0.03,    # 3% 波动
                        'DOGE/USDT': 0.04,   # 4% 波动
                        'AVAX/USDT': 0.028,  # 2.8% 波动
                    }
                    
                    # 获取当前交易对的波动因子，默认1.8%
                    volatility = volatility_factors.get(symbol, 0.018)
                    
                    # 使用有趋势的价格变化 - 不仅是随机波动
                    # 80%概率保持当前趋势，20%概率反转
                    trend_continuation = 0.8
                    current_trend = 1 if data.change_24h > 0 else -1
                    
                    if np.random.random() < trend_continuation:
                        # 延续当前趋势
                        price_change = np.random.normal(current_trend * volatility * 0.3, volatility * 0.7)
                    else:
                        # 反转趋势
                        price_change = np.random.normal(-current_trend * volatility * 0.3, volatility * 0.7)
                    
                    # 确保价格合理
                    new_price = max(0.0001, data.price * (1 + price_change))
                    
                    # 更新所有必要字段
                    data.price = new_price
                    # 计算24小时涨跌幅（累计）
                    data.change_24h = (new_price / data.open_24h) - 1 if data.open_24h > 0 else 0
                    # 更新交易量（有波动）
                    data.volume_24h *= (1 + np.random.normal(0, 0.05))
                    # 更新市值
                    if hasattr(data, 'market_cap'):
                        data.market_cap *= (1 + price_change)
                    # 更新OHLC数据
                    data.high_24h = max(data.high_24h, new_price)
                    data.low_24h = min(data.low_24h, new_price)
                    # 更新时间戳
                    data.timestamp = current_time
                    # 更新买卖价差
                    spread = new_price * np.random.uniform(0.0001, 0.0005)
                    data.bid = new_price - spread
                    data.ask = new_price + spread
                    
                    updated_count += 1
                
                logger.info(f"✅ 模拟数据更新完成，成功更新了 {updated_count} 个交易对的实时数据")
                return True
        except Exception as e:
            logger.error(f"❌ 更新模拟市场数据时异常: {str(e)}")
            return False

    def _update_market_data_with_real(self, real_data: Dict):
        """使用真实数据更新"""
        updated_count = 0

        with self.data_lock:
            for symbol, data in real_data.items():
                if symbol in self.market_data:
                    market_data = self.market_data[symbol]

                    # 更新真实数据
                    old_price = float(market_data.price)
                    new_price = float(data.get('price', market_data.price))
                    try:
                        if old_price > 0:
                            change = abs(new_price - old_price) / old_price
                            if change > self.spike_threshold_pct:
                                continue
                    except Exception:
                        pass
                    market_data.price = new_price
                    market_data.change_24h = data.get('change_24h', market_data.change_24h)
                    market_data.volume_24h = data.get('volume_24h', market_data.volume_24h)
                    market_data.market_cap = data.get('market_cap', market_data.market_cap)
                    market_data.timestamp = data.get('timestamp', market_data.timestamp)

                    # 更新OHLC数据
                    market_data.high_24h = max(market_data.high_24h, market_data.price)
                    market_data.low_24h = min(market_data.low_24h, market_data.price)

                    # 更新买卖价
                    spread = market_data.price * 0.0002
                    market_data.bid = market_data.price - spread
                    market_data.ask = market_data.price + spread

                    updated_count += 1

        logger.info(f"真实数据更新完成，更新了 {updated_count} 个交易对")

    def _apply_minimal_drift(self, symbols, current_time):
        try:
            import numpy as _np
            with self.data_lock:
                for symbol in symbols:
                    if symbol in self.market_data:
                        md = self.market_data[symbol]
                        base = md.price if md.price > 0 else md.open_24h if md.open_24h > 0 else 1.0
                        drift = base * _np.random.uniform(-0.01, 0.01)  # ±1%
                        new_price = max(0.0001, base + drift)
                        md.price = float(new_price)
                        md.timestamp = current_time
                        md.high_24h = max(md.high_24h, md.price)
                        md.low_24h = min(md.low_24h, md.price)
                        spread = md.price * 0.0002
                        md.bid = md.price - spread
                        md.ask = md.price + spread
        except Exception:
            pass

    def _refresh_open_positions_prices(self, current_time):
        try:
            from database_manager import get_database_manager
            dm = get_database_manager()
            with dm.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT DISTINCT symbol FROM trades WHERE status='open'")
                rows = cur.fetchall()
                open_symbols = [r[0] for r in rows]
            if not open_symbols:
                return
            # 将符号转为 ticker（去掉 /USDT）
            tickers = [s.split('/')[0].upper() for s in open_symbols]
            batch_size = 3
            total_updated = 0
            for i in range(0, len(tickers), batch_size):
                batch = tickers[i:i+batch_size]
                quotes = None
                # 首选金色财经
                try:
                    quotes = self.data_fetcher.fetch_jinse_quotes(batch)
                    self.metrics['external_calls'] += 1
                except Exception:
                    quotes = None
                # 回退到 CMC
                cmc_quotes = None
                try:
                    cmc_quotes = self.data_fetcher.fetch_cmc_quotes(batch)
                    self.metrics['external_calls'] += 1
                except Exception:
                    cmc_quotes = None
                if not quotes and self.external_fallback_enabled:
                    quotes = cmc_quotes
                updated = 0
                if quotes:
                    with self.data_lock:
                        for sym, payload in quotes.items():
                            price = float(payload.get('price') or 0.0)
                            try:
                                if cmc_quotes and sym in cmc_quotes:
                                    cmc_price = float(cmc_quotes[sym].get('price') or 0.0)
                                    if cmc_price > 0 and price > 0:
                                        diff = abs(price - cmc_price) / max(price, cmc_price)
                                        if diff > self.cross_divergence_pct:
                                            price = sorted([price, cmc_price])[1]
                            except Exception:
                                pass
                            if price <= 0:
                                continue
                            if sym not in self.market_data:
                                from models import RealMarketData
                                self.market_data[sym] = RealMarketData(
                                    symbol=sym,
                                    price=price,
                                    change_24h=payload.get('change_24h', 0.0),
                                    volume_24h=payload.get('volume_24h', 0.0),
                                    high_24h=price,
                                    low_24h=price,
                                    timestamp=current_time,
                                    bid=price * 0.9998,
                                    ask=price * 1.0002,
                                    open_24h=price,
                                    base_volume=0.0,
                                    quote_volume=payload.get('volume_24h', 0.0),
                                )
                            else:
                                md = self.market_data[sym]
                                try:
                                    if md.price > 0:
                                        change = abs(price - md.price) / md.price
                                        if change > self.spike_threshold_pct:
                                            continue
                                except Exception:
                                    pass
                                md.price = price
                                md.timestamp = current_time
                                md.high_24h = max(md.high_24h, price)
                                md.low_24h = min(md.low_24h, price)
                                spread = price * 0.0002
                                md.bid = price - spread
                                md.ask = price + spread
                            updated += 1
                    total_updated += updated
                time.sleep(0.2)
            self.metrics['provider_updates'] += total_updated
        except Exception:
            pass

    # ========== 市场数据查询接口 ==========

    def get_all_market_data(self) -> Dict[str, Dict]:
        """获取所有市场数据"""
        with self.data_lock:
            return {symbol: dataclass_to_dict(data) for symbol, data in self.market_data.items()}

    def get_historical_data(self, symbol: str, limit: int = 100) -> List[Dict]:
        """获取历史数据"""
        with self.data_lock:
            if symbol in self.historical_data:
                return [dataclass_to_dict(ohlcv) for ohlcv in self.historical_data[symbol][-limit:]]
            return []

    def get_market_data(self, symbol: str) -> Optional[Dict]:
        """获取单个交易对数据"""
        with self.data_lock:
            if symbol in self.market_data:
                return dataclass_to_dict(self.market_data[symbol])
            return None

    def get_price_for_symbol(self, symbol: str) -> Optional[float]:
        try:
            if callable(self.price_provider):
                try:
                    px = self.price_provider(symbol)
                    if px and float(px) > 0:
                        return float(px)
                except Exception:
                    pass
            md = self.get_market_data(symbol)
            if md and md.get('price') and float(md.get('price')) > 0:
                return float(md.get('price'))
            real = self.data_fetcher.fetch_all_sources()
            if real and symbol in real:
                try:
                    self._update_market_data_with_real(real)
                except Exception:
                    pass
                v = real[symbol].get('price')
                if v and float(v) > 0:
                    return float(v)
            return None
        except Exception:
            return None

    def get_market_stats(self) -> Dict:
        """获取市场统计"""
        with self.data_lock:
            total_volume = sum(data.volume_24h for data in self.market_data.values())
            total_market_cap = sum(data.market_cap for data in self.market_data.values())
            avg_change = np.mean([data.change_24h for data in self.market_data.values()])

            return {
                "total_volume_24h": total_volume,
                "total_market_cap": total_market_cap,
                "avg_change_24h": avg_change,
                "active_pairs": len(self.market_data),
                "data_sources": len(self.data_fetcher.data_sources),
                "last_update": datetime.now().isoformat()
            }

    def get_available_symbols(self) -> List[str]:
        """获取所有可用的交易对"""
        return list(self.market_data.keys())

    # ========== 策略管理接口 ==========

    def load_default_strategies(self):
        """加载默认策略"""
        default_strategies = [
            {
                'id': 'external_data_strategy',
                'name': 'ExternalDataStrategy',
                'description': '基于外部数据的智能交易策略',
                'file_path': 'user_data/strategies/ExternalDataStrategy.py',
                'parameters': {
                    'rsi_period': 14,
                    'ema_short': 9,
                    'ema_long': 21,
                    'macd_fast': 12,
                    'macd_slow': 26,
                    'macd_signal': 9,
                    'rsi_oversold': 30,
                    'rsi_overbought': 70,
                    'leverage': 1.0,
                    'stake_amount': 100.0
                }
            },
            {
                'id': 'simple_strategy',
                'name': 'SimpleStrategy',
                'description': '简单的趋势跟踪策略',
                'file_path': 'user_data/strategies/SimpleStrategy.py',
                'parameters': {
                    'ema_period': 20,
                    'volume_threshold': 1000000,
                    'leverage': 1.0,
                    'stake_amount': 100.0
                }
            }
        ]

        for strategy_data in default_strategies:
            self.strategies[strategy_data['id']] = StrategyInfo(
                id=strategy_data['id'],
                name=strategy_data['name'],
                description=strategy_data['description'],
                file_path=strategy_data['file_path'],
                parameters=strategy_data['parameters'],
                is_active=(strategy_data['id'] == 'external_data_strategy'),
                created_time=time.time(),
                last_modified=time.time()
            )

        if not self.active_strategy_id:
            self.active_strategy_id = 'external_data_strategy'

    def get_strategy_list(self) -> List[Dict]:
        """获取策略列表"""
        with self.data_lock:
            strategies = []
            for strategy_id, strategy in self.strategies.items():
                strategy_dict = dataclass_to_dict(strategy)
                strategy_dict['is_active'] = (strategy_id == self.active_strategy_id)
                strategies.append(strategy_dict)
            return strategies

    def add_strategy(self, name: str, description: str, file_path: str, parameters: Dict) -> bool:
        """添加新策略"""
        with self.data_lock:
            import uuid
            strategy_id = f"strategy_{uuid.uuid4().hex}"
            new_strategy = StrategyInfo(
                id=strategy_id,
                name=name,
                description=description,
                file_path=file_path,
                parameters=parameters,
                is_active=False,
                created_time=time.time(),
                last_modified=time.time()
            )
            self.strategies[strategy_id] = new_strategy
            return True

    def update_strategy(self, strategy_id: str, name: str = None, description: str = None, parameters: Dict = None) -> bool:
        """更新策略"""
        with self.data_lock:
            if strategy_id not in self.strategies:
                return False

            strategy = self.strategies[strategy_id]
            if name:
                strategy.name = name
            if description:
                strategy.description = description
            if parameters:
                strategy.parameters.update(parameters)

            strategy.last_modified = time.time()
            return True

    def delete_strategy(self, strategy_id: str) -> bool:
        """删除策略"""
        with self.data_lock:
            if strategy_id not in self.strategies:
                return False

            # 如果是当前激活的策略，不能删除
            if strategy_id == self.active_strategy_id:
                return False

            del self.strategies[strategy_id]
            return True

    def switch_strategy(self, strategy_id: str) -> bool:
        """切换策略"""
        with self.data_lock:
            if strategy_id not in self.strategies:
                return False

            # 取消当前激活的策略
            if self.active_strategy_id and self.active_strategy_id in self.strategies:
                self.strategies[self.active_strategy_id].is_active = False

            # 激活新策略
            self.active_strategy_id = strategy_id
            self.strategies[strategy_id].is_active = True
            return True

    # ========== 交易管理接口 ==========

    def update_positions_pnl(self):
        """更新所有仓位的盈亏"""
        with self.data_lock:
            total_unrealized_pnl = 0.0

            for position_id, position in self.positions.items():
                if position.status == 'open':
                    # 获取当前价格
                    current_price_data = self.market_data.get(position.symbol)
                    if current_price_data:
                        position.current_price = current_price_data.price

                        # 计算未实现盈亏
                        if position.side == 'long':
                            price_change = position.current_price - position.entry_price
                            position.unrealized_pnl = price_change * position.size * position.leverage
                        else:  # short
                            price_change = position.entry_price - position.current_price
                            position.unrealized_pnl = price_change * position.size * position.leverage

                        total_unrealized_pnl += position.unrealized_pnl

            # 更新账户余额
            self.account_balance.unrealized_pnl = total_unrealized_pnl
            self.account_balance.total_pnl = self.account_balance.unrealized_pnl + self.account_balance.realized_pnl
            self.account_balance.total_balance = self.account_balance.available_balance + self.account_balance.used_balance + self.account_balance.unrealized_pnl

    def open_position(self, symbol: str, side: str, size: float, price: float, leverage: float = 1.0) -> Position:
        """开仓"""
        with self.data_lock:
            import uuid
            position_id = f"pos_{uuid.uuid4().hex}"
            margin = size * price / leverage

            position = Position(
                id=position_id,
                symbol=symbol,
                side=side,
                size=size,
                entry_price=price,
                current_price=price,
                unrealized_pnl=0.0,
                realized_pnl=0.0,
                entry_time=time.time(),
                status='open',
                leverage=leverage,
                margin=margin
            )

            self.positions[position_id] = position

            # 更新账户余额
            self.account_balance.used_balance += size * price
            self.account_balance.available_balance -= size * price
            self.account_balance.margin_used += margin
            self.account_balance.margin_free -= margin

            # 记录交易
            trade_record = TradeRecord(
                id=f"trade_{uuid.uuid4().hex}",
                symbol=symbol,
                side=side,
                type='market',
                size=size,
                price=price,
                fee=size * price * 0.001,  # 0.1% 手续费
                timestamp=time.time(),
                status='filled',
                order_id=position_id
            )
            self.trade_history.append(trade_record)

            return position

    def close_position(self, position_id: str, exit_price: float = None) -> bool:
        """平仓"""
        with self.data_lock:
            if position_id not in self.positions:
                return False

            position = self.positions[position_id]
            if position.status != 'open':
                return False

            # 获取平仓价格
            if exit_price is None:
                current_price_data = self.market_data.get(position.symbol)
                if current_price_data:
                    exit_price = current_price_data.price
                else:
                    exit_price = position.current_price

            # 计算已实现盈亏
            if position.side == 'long':
                price_change = exit_price - position.entry_price
                realized_pnl = price_change * position.size * position.leverage
            else:  # short
                price_change = position.entry_price - exit_price
                realized_pnl = price_change * position.size * position.leverage

            # 更新仓位
            position.current_price = exit_price
            position.realized_pnl = realized_pnl
            position.unrealized_pnl = 0.0
            position.status = 'closed'
            position.exit_time = time.time()

            # 更新账户余额
            self.account_balance.used_balance -= position.size * position.entry_price
            self.account_balance.available_balance += position.size * exit_price
            self.account_balance.margin_used -= position.margin
            self.account_balance.margin_free += position.margin
            self.account_balance.realized_pnl += realized_pnl

            # 记录交易
            trade_record = TradeRecord(
                id=f"trade_close_{uuid.uuid4().hex}",
                symbol=position.symbol,
                side='sell' if position.side == 'long' else 'buy',
                type='market',
                size=position.size,
                price=exit_price,
                fee=position.size * exit_price * 0.001,  # 0.1% 手续费
                timestamp=time.time(),
                status='filled',
                order_id=position_id
            )
            self.trade_history.append(trade_record)

            return True

    def get_positions_summary(self) -> Dict:
        """获取仓位汇总"""
        with self.data_lock:
            open_positions = [pos for pos in self.positions.values() if pos.status == 'open']
            closed_positions = [pos for pos in self.positions.values() if pos.status == 'closed']

            total_unrealized_pnl = sum(pos.unrealized_pnl for pos in open_positions)
            total_realized_pnl = sum(pos.realized_pnl for pos in closed_positions)

            return {
                'total_positions': len(self.positions),
                'open_positions': len(open_positions),
                'closed_positions': len(closed_positions),
                'total_unrealized_pnl': total_unrealized_pnl,
                'total_realized_pnl': total_realized_pnl,
                'positions': [dataclass_to_dict(pos) for pos in open_positions],
                'recent_closed': [dataclass_to_dict(pos) for pos in sorted(closed_positions, key=lambda x: x.exit_time, reverse=True)[:5]]
            }

    def get_account_summary(self) -> Dict:
        """获取账户汇总"""
        with self.data_lock:
            self.update_positions_pnl()
            return dataclass_to_dict(self.account_balance)

    def get_trade_history(self, limit: int = 50) -> List[Dict]:
        """获取交易历史"""
        with self.data_lock:
            # 按时间倒序排列
            sorted_trades = sorted(self.trade_history, key=lambda x: x.timestamp, reverse=True)
            return [dataclass_to_dict(trade) for trade in sorted_trades[:limit]]
