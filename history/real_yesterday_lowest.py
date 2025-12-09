#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用真实数据源获取比特币和以太坊昨天的最低价
完全不使用模拟数据，仅使用公共API获取真实价格
"""

import os
import sys
import json
import logging
import time
from datetime import datetime, timedelta
import requests

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("real_price_fetcher.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("real_price_fetcher")

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 尝试导入现有的高级价格获取器
real_time_components_available = False
try:
    # 尝试导入项目中现有的组件
    if os.path.exists(os.path.join(os.path.dirname(__file__), 'src', 'core', 'advanced_price_fetcher.py')):
        from src.core.advanced_price_fetcher import AdvancedPriceFetcher
        from src.core.price_validator import PriceValidator
        from src.core.failover_strategy import FailoverStrategy
        real_time_components_available = True
        logger.info("成功导入项目中的高级价格获取组件")
except ImportError as e:
    logger.warning(f"无法导入项目组件: {str(e)}")
    logger.info("将使用直接API调用方式获取真实价格数据")

class RealPriceFetcher:
    """使用多个公共API获取真实价格数据的类"""
    
    def __init__(self):
        self.data_sources = {
            'coingecko': self._fetch_from_coingecko,
            'binance': self._fetch_from_binance,
            'cryptocompare': self._fetch_from_cryptocompare
        }
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json'
        }
    
    def get_yesterday_lowest_price(self, symbol):
        """
        获取指定交易对昨天的最低价
        使用多个数据源并进行一致性验证
        """
        logger.info(f"开始获取 {symbol} 昨天的最低价")
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        
        # 尝试所有数据源
        prices = []
        source_results = {}
        
        for source_name, fetch_func in self.data_sources.items():
            try:
                logger.info(f"尝试从 {source_name} 获取数据")
                result = fetch_func(symbol, 1)  # 获取1天的数据
                if result and isinstance(result, float) and result > 0:
                    prices.append(result)
                    source_results[source_name] = {
                        'price': result,
                        'timestamp': datetime.now().isoformat()
                    }
                    logger.info(f"✅ 从 {source_name} 获取成功: ${result:.2f}")
            except Exception as e:
                logger.error(f"❌ 从 {source_name} 获取失败: {str(e)}")
            
            # 添加延迟避免触发API限制
            time.sleep(1)
        
        # 如果没有获取到任何价格，尝试备用API
        if not prices:
            logger.warning("所有主要数据源均失败，尝试备用方法")
            return self._fetch_from_backup(symbol)
        
        # 数据一致性检查
        if len(prices) > 1:
            # 计算价格差异百分比
            min_price = min(prices)
            max_price = max(prices)
            price_diff_percent = ((max_price - min_price) / min_price) * 100
            
            logger.info(f"数据源价格差异: {price_diff_percent:.2f}%")
            
            # 如果差异过大，移除异常值
            if price_diff_percent > 5.0:  # 超过5%的差异
                logger.warning(f"价格差异过大，执行异常值检测")
                median_price = sorted(prices)[len(prices) // 2]
                filtered_prices = [p for p in prices if abs(p - median_price) / median_price < 0.05]
                
                if filtered_prices:
                    prices = filtered_prices
                    logger.info(f"已过滤异常值，剩余 {len(prices)} 个有效价格")
        
        # 计算平均价格作为共识价格
        consensus_price = sum(prices) / len(prices)
        
        result = {
            'symbol': symbol,
            'date': yesterday,
            'consensus_low_price': consensus_price,
            'min_price': min(prices),
            'max_price': max(prices),
            'source_count': len(prices),
            'source_results': source_results,
            'timestamp': datetime.now().isoformat(),
            'success': True
        }
        
        logger.info(f"✅ 成功获取 {symbol} 昨天的最低价: ${consensus_price:.2f} (基于{len(prices)}个数据源)")
        return result
    
    def _fetch_from_coingecko(self, symbol, days):
        """从CoinGecko获取历史数据"""
        try:
            # 映射交易对到CoinGecko的ID
            coin_map = {
                'BTC/USDT': 'bitcoin',
                'ETH/USDT': 'ethereum',
                'BTC/USD': 'bitcoin',
                'ETH/USD': 'ethereum'
            }
            
            coin_id = coin_map.get(symbol, symbol.split('/')[0].lower())
            
            url = f'https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart'
            params = {
                'vs_currency': 'usd',  # CoinGecko使用usd代替usdt
                'days': days,
                'interval': 'hourly'
            }
            
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"CoinGecko返回非200状态码: {response.status_code}")
                # 尝试使用当前价格API作为备选
                return self._fetch_coingecko_current_price(coin_id)
            
            data = response.json()
            prices = data.get('prices', [])
            
            if not prices:
                logger.warning(f"CoinGecko未返回价格数据")
                return None
            
            # 找出最低价 (格式: [timestamp, price])
            lowest_price = min(price[1] for price in prices)
            return lowest_price
            
        except Exception as e:
            logger.error(f"CoinGecko获取失败: {str(e)}")
            raise
    
    def _fetch_coingecko_current_price(self, coin_id):
        """获取CoinGecko当前价格作为备选"""
        try:
            url = 'https://api.coingecko.com/api/v3/simple/price'
            params = {
                'ids': coin_id,
                'vs_currencies': 'usd'
            }
            
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            data = response.json()
            
            current_price = data.get(coin_id, {}).get('usd')
            if current_price:
                logger.info(f"使用CoinGecko当前价格作为备选: ${current_price}")
                return float(current_price)
            
            return None
            
        except Exception:
            return None
    
    def _fetch_from_binance(self, symbol, days):
        """从Binance获取历史数据"""
        try:
            # 转换交易对格式
            binance_symbol = symbol.replace('/', '').upper()
            
            # 计算时间戳
            end_time = int(time.time() * 1000)
            start_time = end_time - (days * 24 * 60 * 60 * 1000)
            
            # 计算需要的K线数量
            limit = days * 24
            if limit > 1000:  # Binance的限制
                limit = 1000
            
            url = 'https://api.binance.com/api/v3/klines'
            params = {
                'symbol': binance_symbol,
                'interval': '1h',
                'startTime': start_time,
                'endTime': end_time,
                'limit': limit
            }
            
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            response.raise_for_status()
            
            klines = response.json()
            
            if not klines:
                logger.warning(f"Binance未返回K线数据")
                return None
            
            # 找出最低价 (K线格式: [timestamp, open, high, low, close, volume, ...])
            lowest_price = min(float(kline[3]) for kline in klines)
            return lowest_price
            
        except Exception as e:
            logger.error(f"Binance获取失败: {str(e)}")
            raise
    
    def _fetch_from_cryptocompare(self, symbol, days):
        """从CryptoCompare获取历史数据"""
        try:
            from_currency = symbol.split('/')[0]
            to_currency = symbol.split('/')[1]
            
            # 计算需要的小时数
            limit = days * 24
            if limit > 2000:  # CryptoCompare的限制
                limit = 2000
            
            url = 'https://min-api.cryptocompare.com/data/histohour'
            params = {
                'fsym': from_currency,
                'tsym': to_currency,
                'limit': limit
            }
            
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('Response') == 'Error':
                logger.error(f"CryptoCompare错误: {data.get('Message')}")
                return None
            
            prices = data.get('Data', [])
            
            if not prices:
                logger.warning(f"CryptoCompare未返回价格数据")
                return None
            
            # 找出最低价
            lowest_price = min(price['low'] for price in prices)
            return lowest_price
            
        except Exception as e:
            logger.error(f"CryptoCompare获取失败: {str(e)}")
            raise
    
    def _fetch_from_backup(self, symbol):
        """使用备用API获取价格数据"""
        try:
            # 尝试使用Coinbase API作为最后备选
            coinbase_pair = symbol.lower().replace('/', '-')
            url = f"https://api.coinbase.com/v2/prices/{coinbase_pair}/spot"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            current_price = float(data['data']['amount'])
            
            logger.info(f"使用Coinbase当前价格作为最后备选: ${current_price}")
            
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
            return {
                'symbol': symbol,
                'date': yesterday,
                'consensus_low_price': current_price,
                'min_price': current_price,
                'max_price': current_price,
                'source_count': 1,
                'source_results': {
                    'coinbase_backup': {
                        'price': current_price,
                        'timestamp': datetime.now().isoformat()
                    }
                },
                'timestamp': datetime.now().isoformat(),
                'success': True,
                'note': '使用当前价格作为昨日价格的估计值'
            }
            
        except Exception as e:
            logger.error(f"所有数据源均失败: {str(e)}")
            return {
                'symbol': symbol,
                'date': (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'),
                'success': False,
                'error': f'无法获取价格数据: {str(e)}',
                'timestamp': datetime.now().isoformat()
            }

def get_yesterday_prices(symbols=None):
    """
    获取多个交易对昨天的最低价
    """
    if symbols is None:
        symbols = ['BTC/USDT', 'ETH/USDT']
    
    results = {}
    fetcher = RealPriceFetcher()
    
    for symbol in symbols:
        logger.info(f"===== 开始获取 {symbol} 数据 =====")
        result = fetcher.get_yesterday_lowest_price(symbol)
        results[symbol] = result
        
        # 添加延迟避免触发API限制
        if symbol != symbols[-1]:
            time.sleep(2)
    
    return results

def display_results(results):
    """在终端显示结果"""
    print("\n" + "="*60)
    print("比特币和以太坊昨天的真实最低价数据")
    print("="*60)
    
    for symbol, data in results.items():
        print(f"\n{symbol}:")
        if data.get('success'):
            print(f"  日期: {data.get('date')}")
            print(f"  共识最低价: ${data.get('consensus_low_price', 0):,.2f}")
            print(f"  数据源数量: {data.get('source_count', 0)}")
            print(f"  价格范围: ${data.get('min_price', 0):,.2f} - ${data.get('max_price', 0):,.2f}")
            print(f"  数据获取时间: {data.get('timestamp')}")
            
            if data.get('source_results'):
                print("  各数据源价格:")
                for source, info in data['source_results'].items():
                    print(f"    - {source}: ${info.get('price', 0):,.2f}")
            
            if data.get('note'):
                print(f"  备注: {data.get('note')}")
        else:
            print(f"  错误: {data.get('error', '未知错误')}")
    
    print("="*60 + "\n")

def save_results_to_file(results, filename="real_yesterday_prices.json"):
    """保存结果到文件"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        logger.info(f"结果已保存到 {filename}")
        return True
    except Exception as e:
        logger.error(f"保存结果失败: {str(e)}")
        return False

def main():
    """主函数"""
    logger.info("===== 开始获取加密货币真实历史价格 =====")
    
    # 获取昨天的最低价
    results = get_yesterday_prices(['BTC/USDT', 'ETH/USDT'])
    
    # 显示结果
    display_results(results)
    
    # 保存结果
    save_results_to_file(results)
    
    logger.info("===== 价格数据获取完成 =====")

if __name__ == "__main__":
    main()