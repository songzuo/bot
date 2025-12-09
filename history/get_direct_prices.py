#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接使用公共API获取比特币和以太坊的实时价格和历史最低价
"""

import requests
import time
from datetime import datetime, timedelta
import json

def get_historical_data(symbol, days=1):
    """使用CoinGecko API获取历史数据"""
    try:
        # 映射交易对到CoinGecko的ID
        coin_map = {
            'BTC/USDT': 'bitcoin',
            'ETH/USDT': 'ethereum'
        }
        
        coin_id = coin_map.get(symbol, symbol.split('/')[0].lower())
        
        # 获取历史市场数据
        url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
        params = {
            'vs_currency': 'usd',
            'days': days,
            'interval': 'hourly'
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        prices = data.get('prices', [])
        
        if not prices:
            return None
        
        # 找出最低价
        lowest_price = min(price[1] for price in prices)
        
        return {
            'symbol': symbol,
            'historical_prices': prices,
            'lowest_price': lowest_price,
            'data_points': len(prices),
            'source': 'CoinGecko API'
        }
    
    except Exception as e:
        print(f"获取{symbol}历史数据失败: {str(e)}")
        return None

def get_current_price(symbol):
    """使用CoinGecko API获取当前价格"""
    try:
        # 映射交易对到CoinGecko的ID
        coin_map = {
            'BTC/USDT': 'bitcoin',
            'ETH/USDT': 'ethereum'
        }
        
        coin_id = coin_map.get(symbol, symbol.split('/')[0].lower())
        
        # 获取当前市场数据
        url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            'ids': coin_id,
            'vs_currencies': 'usd'
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        current_price = data.get(coin_id, {}).get('usd')
        
        if current_price is None:
            # 尝试使用另一个API端点
            url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
            params = {
                'localization': 'false',
                'tickers': 'false',
                'market_data': 'true',
                'community_data': 'false',
                'developer_data': 'false',
                'sparkline': 'false'
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            current_price = data.get('market_data', {}).get('current_price', {}).get('usd')
        
        return {
            'symbol': symbol,
            'current_price': current_price,
            'source': 'CoinGecko API'
        }
    
    except Exception as e:
        print(f"获取{symbol}实时价格失败: {str(e)}")
        # 尝试使用备用API
        return get_current_price_alternative(symbol)

def get_current_price_alternative(symbol):
    """使用备用API获取当前价格"""
    try:
        # 使用CryptoCompare API
        from_currency = symbol.split('/')[0]
        to_currency = symbol.split('/')[1]
        
        url = f"https://min-api.cryptocompare.com/data/price"
        params = {
            'fsym': from_currency,
            'tsyms': to_currency
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        current_price = data.get(to_currency)
        
        if current_price is not None:
            return {
                'symbol': symbol,
                'current_price': current_price,
                'source': 'CryptoCompare API'
            }
    
    except Exception as e:
        print(f"使用备用API获取{symbol}价格失败: {str(e)}")
    
    return None

def get_coinbase_price(symbol):
    """使用Coinbase API获取价格"""
    try:
        # 转换交易对格式为Coinbase格式
        coinbase_pair = symbol.lower().replace('/', '-')
        
        url = f"https://api.coinbase.com/v2/prices/{coinbase_pair}/spot"
        
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        current_price = float(data.get('data', {}).get('amount', 0))
        
        return {
            'symbol': symbol,
            'current_price': current_price,
            'source': 'Coinbase API'
        }
    
    except Exception as e:
        print(f"使用Coinbase API获取{symbol}价格失败: {str(e)}")
        return None

def print_results(btc_historical, btc_current, eth_historical, eth_current):
    """打印结果"""
    print("="*60)
    print("加密货币价格查询结果 (使用公共API)")
    print(f"查询时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    # 打印比特币结果
    print("\n[比特币 (BTC/USDT)]")
    if btc_historical and btc_historical.get('lowest_price') is not None:
        print(f"昨天最低价: ${btc_historical['lowest_price']:.2f}")
        print(f"数据源: {btc_historical['source']}")
    else:
        print("获取昨天最低价失败")
    
    if btc_current and btc_current.get('current_price') is not None:
        print(f"实时价格: ${btc_current['current_price']:.2f}")
        print(f"数据源: {btc_current['source']}")
    else:
        print("获取实时价格失败")
    
    # 打印以太坊结果
    print("\n[以太坊 (ETH/USDT)]")
    if eth_historical and eth_historical.get('lowest_price') is not None:
        print(f"昨天最低价: ${eth_historical['lowest_price']:.2f}")
        print(f"数据源: {eth_historical['source']}")
    else:
        print("获取昨天最低价失败")
    
    if eth_current and eth_current.get('current_price') is not None:
        print(f"实时价格: ${eth_current['current_price']:.2f}")
        print(f"数据源: {eth_current['source']}")
    else:
        print("获取实时价格失败")
    
    print("="*60)

def main():
    """主函数"""
    print("开始使用公共API获取加密货币价格数据...")
    
    # 获取比特币数据
    print("\n获取比特币数据...")
    btc_historical = get_historical_data('BTC/USDT')
    print(f"比特币历史数据: {btc_historical}")
    
    btc_current = get_current_price('BTC/USDT')
    if not btc_current or btc_current.get('current_price') is None:
        print("尝试使用Coinbase API...")
        btc_current = get_coinbase_price('BTC/USDT')
    print(f"比特币实时价格: {btc_current}")
    
    # 获取以太坊数据
    print("\n获取以太坊数据...")
    eth_historical = get_historical_data('ETH/USDT')
    print(f"以太坊历史数据: {eth_historical}")
    
    eth_current = get_current_price('ETH/USDT')
    if not eth_current or eth_current.get('current_price') is None:
        print("尝试使用Coinbase API...")
        eth_current = get_coinbase_price('ETH/USDT')
    print(f"以太坊实时价格: {eth_current}")
    
    # 打印结果
    print_results(btc_historical, btc_current, eth_historical, eth_current)
    
    # 保存结果
    results = {
        'timestamp': datetime.now().isoformat(),
        'btc': {
            'historical': btc_historical,
            'current': btc_current
        },
        'eth': {
            'historical': eth_historical,
            'current': eth_current
        }
    }
    
    with open('direct_price_results.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print("\n结果已保存到 direct_price_results.json 文件")

if __name__ == "__main__":
    main()