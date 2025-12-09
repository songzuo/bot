#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
交易信号生成和开仓测试脚本
用于快速测试交易信号生成和开仓功能
"""

import logging
import time
import random
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("test_trading.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("TestTrading")

class TradingSignal:
    """交易信号类"""
    def __init__(self, symbol, signal_type, entry_price, timestamp):
        self.symbol = symbol
        self.signal_type = signal_type
        self.entry_price = entry_price
        self.timestamp = timestamp

class TradingPosition:
    """交易仓位类"""
    def __init__(self, symbol, side, size, entry_price, leverage=1):
        self.symbol = symbol
        self.side = side
        self.size = size
        self.entry_price = entry_price
        self.current_price = entry_price
        self.leverage = leverage
        self.status = 'open'
        self.entry_time = time.time()
        self.stop_loss = None
        self.take_profit = None
        self.margin_used = size * entry_price / leverage

class SimpleTradingEngine:
    """简化的交易引擎，用于测试交易信号生成和开仓"""
    
    def __init__(self):
        self.positions = {}
        self.max_positions = 5
        self.risk_per_trade = 0.02
        self.account_balance = 100000
        self.available_balance = 100000
        self.mock_symbols = ['BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'ADA/USDT', 'XRP/USDT', 'DOGE/USDT', 'AVAX/USDT']
        self.analysis_interval = 10  # 每10秒分析一次
        self.last_analysis_time = 0
        self.logger = logger
        
    def generate_mock_market_data(self):
        """生成高度优化的模拟市场数据，确保能产生交易信号"""
        self.logger.info("⚠️ 测试模式：使用高度优化的模拟市场数据")
        mock_data = {}
        
        # 为不同币种设置合理的价格范围
        price_ranges = {
            'BTC': {'base': 50000, 'range': 5000},
            'ETH': {'base': 3000, 'range': 300},
            'BNB': {'base': 500, 'range': 50},
            'SOL': {'base': 100, 'range': 10},
            'ADA': {'base': 1, 'range': 0.1},
            'XRP': {'base': 0.5, 'range': 0.05},
            'DOGE': {'base': 0.15, 'range': 0.02},
            'AVAX': {'base': 40, 'range': 5}
        }
        
        for symbol in self.mock_symbols:
            symbol_base = symbol.split('/')[0]
            if symbol_base in price_ranges:
                # 使用特定币种的价格范围
                range_data = price_ranges[symbol_base]
                # 80%的概率价格偏向上涨
                bias = random.uniform(0, 1)
                if bias < 0.8:
                    price = range_data['base'] + random.uniform(0, range_data['range'])
                else:
                    price = range_data['base'] - random.uniform(0, range_data['range'])
            else:
                price = 100
            
            # 强烈偏向上涨的24小时变化（4%-10%）
            change_24h = random.uniform(0.04, 0.10)
            
            # 高成交量
            volume_24h = 15000000 + random.randint(0, 15000000)
            
            mock_data[symbol] = {
                'price': price,
                'change_24h': change_24h,
                'volume_24h': volume_24h,
                'high_24h': price * (1 + random.uniform(0.03, 0.06)),
                'low_24h': price * (1 - random.uniform(0.01, 0.02))
            }
            self.logger.info(f"📈 生成模拟数据: {symbol} - 价格: {price:.2f}, 24h变化: {change_24h:.4f}, 成交量: {volume_24h:,}")
        
        return mock_data
    
    def analyze_market_signals(self, market_data):
        """分析市场数据并生成交易信号 - 使用宽松的条件确保生成信号"""
        signals = []
        current_time = time.time()
        
        # 分析每个币种
        for symbol, data in market_data.items():
            # 如果该币种已有持仓，跳过
            if symbol in self.positions:
                self.logger.debug(f"⏭️ {symbol} 已有持仓，跳过信号生成")
                continue
            
            # 宽松的信号生成条件，几乎一定会生成做多信号
            # 1. 24小时变化为正
            # 2. 成交量足够大
            if data['change_24h'] > 0 and data['volume_24h'] > 10000000:
                signal = TradingSignal(
                    symbol=symbol,
                    signal_type='long',
                    entry_price=data['price'],
                    timestamp=current_time
                )
                signals.append(signal)
                self.logger.info(f"📊 生成交易信号: {symbol} {signal.signal_type} @ {signal.entry_price:.2f}")
        
        return signals
    
    def calculate_position_size(self, entry_price, risk_percent=0.02):
        """计算仓位大小"""
        risk_amount = self.account_balance * risk_percent
        position_size = risk_amount / entry_price * self.max_leverage
        return position_size
    
    def execute_signal(self, signal, current_price):
        """执行交易信号并开仓"""
        # 检查仓位数量限制
        if len(self.positions) >= self.max_positions:
            self.logger.warning(f"⚠️ 已达到最大仓位限制 ({self.max_positions})")
            return False
        
        # 计算仓位大小
        leverage = 2  # 使用固定杠杆
        self.max_leverage = leverage  # 设置实例变量以便calculate_position_size使用
        position_size = self.calculate_position_size(current_price, self.risk_per_trade)
        
        # 创建仓位
        position = TradingPosition(
            symbol=signal.symbol,
            side=signal.signal_type,
            size=position_size,
            entry_price=current_price,
            leverage=leverage
        )
        
        # 设置止损止盈
        if signal.signal_type == 'long':
            position.stop_loss = current_price * 0.98  # 2%止损
            position.take_profit = current_price * 1.04  # 4%止盈
        else:
            position.stop_loss = current_price * 1.02  # 2%止损
            position.take_profit = current_price * 0.96  # 4%止盈
        
        # 记录仓位
        self.positions[signal.symbol] = position
        
        # 更新可用余额
        self.available_balance -= position.margin_used
        
        self.logger.info(f"✅ 成功开仓: {signal.symbol} {signal.signal_type}")
        self.logger.info(f"  ├── 价格: {current_price:.2f}")
        self.logger.info(f"  ├── 数量: {position_size:.6f}")
        self.logger.info(f"  ├── 杠杆: {leverage}x")
        self.logger.info(f"  ├── 使用保证金: {position.margin_used:.2f}")
        self.logger.info(f"  ├── 止损: {position.stop_loss:.2f}")
        self.logger.info(f"  ├── 止盈: {position.take_profit:.2f}")
        self.logger.info(f"  └── 剩余可用余额: {self.available_balance:.2f}")
        
        return True
    
    def trading_loop(self):
        """主交易循环"""
        self.logger.info(f"🔄 测试交易循环已启动，每{self.analysis_interval}秒分析一次市场")
        self.logger.info(f"🧪 测试模式：使用高度优化的模拟数据和宽松的信号条件")
        
        try:
            while True:
                current_time = time.time()
                
                # 检查是否需要分析市场数据
                if current_time - self.last_analysis_time >= self.analysis_interval:
                    self.last_analysis_time = current_time
                    
                    # 生成模拟市场数据
                    self.logger.info("🔍 开始市场分析周期")
                    market_data = self.generate_mock_market_data()
                    
                    # 分析市场信号
                    signals = self.analyze_market_signals(market_data)
                    self.logger.info(f"📋 分析完成，生成{len(signals)}个交易信号")
                    
                    # 执行交易信号
                    for signal in signals:
                        try:
                            current_price = market_data.get(signal.symbol, {}).get('price', signal.entry_price)
                            self.execute_signal(signal, current_price)
                        except Exception as e:
                            self.logger.error(f"❌ 执行交易信号失败: {signal.symbol}, 错误: {e}")
                    
                    # 检查当前持仓
                    self.logger.info(f"📊 当前持有仓位数量: {len(self.positions)}")
                    
                    # 如果已经有足够的仓位，退出循环
                    if len(self.positions) >= self.max_positions:
                        self.logger.info(f"✅ 已达到最大仓位数量 ({self.max_positions})，测试完成")
                        break
                
                # 短暂休眠
                time.sleep(1)
                
        except KeyboardInterrupt:
            self.logger.info("🛑 测试已手动停止")
        except Exception as e:
            self.logger.error(f"❌ 交易循环异常: {e}")
        finally:
            self.logger.info("📊 测试结果总结")
            self.logger.info(f"  ├── 成功开仓数量: {len(self.positions)}")
            self.logger.info(f"  ├── 初始账户余额: {self.account_balance:.2f}")
            self.logger.info(f"  ├── 剩余可用余额: {self.available_balance:.2f}")
            self.logger.info(f"  └── 已使用保证金: {self.account_balance - self.available_balance:.2f}")
            
            # 打印详细的仓位信息
            for symbol, position in self.positions.items():
                self.logger.info(f"  📈 仓位: {symbol} {position.side}")
                self.logger.info(f"    ├── 价格: {position.entry_price:.2f}")
                self.logger.info(f"    ├── 数量: {position.size:.6f}")
                self.logger.info(f"    ├── 杠杆: {position.leverage}x")
                self.logger.info(f"    └── 使用保证金: {position.margin_used:.2f}")

if __name__ == "__main__":
    logger.info("🚀 启动交易信号和开仓测试")
    logger.info(f"⏰ 当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 创建并启动交易引擎
    engine = SimpleTradingEngine()
    engine.trading_loop()
    
    logger.info("✅ 测试完成")