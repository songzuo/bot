import requests
import json
from datetime import datetime

def get_real_market_data():
    """获取真实的CoinGecko市场数据"""
    try:
        # 获取主要币种的真实价格
        coins = [
            'bitcoin', 'ethereum', 'binancecoin', 'solana', 'cardano',
            'avalanche-2', 'chainlink', 'polkadot', 'uniswap', 'ripple',
            'stellar', 'litecoin', 'polygon', 'cosmos', 'algorand'
        ]
        
        url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            'ids': ','.join(coins),
            'vs_currencies': 'usd',
            'include_24hr_change': 'true',
            'include_24hr_vol': 'true',
            'include_market_cap': 'true'
        }
        
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"CoinGecko API返回错误: {response.status_code}")
            return None
    except Exception as e:
        print(f"获取CoinGecko数据失败: {e}")
        return None

def get_system_market_data():
    """获取系统内部的市场数据"""
    try:
        response = requests.get("http://localhost:9000/api/v1/market/prices", timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"系统API返回错误: {response.status_code}")
            return None
    except Exception as e:
        print(f"获取系统数据失败: {e}")
        return None

def compare_prices():
    """对比真实数据与系统数据"""
    print("正在获取真实市场数据...")
    real_data = get_real_market_data()
    
    print("正在获取系统市场数据...")
    system_data = get_system_market_data()
    
    if not real_data or not system_data:
        print("无法获取数据，对比失败")
        return
    
    # 币种映射
    coin_mapping = {
        'bitcoin': 'BTC/USDT',
        'ethereum': 'ETH/USDT',
        'binancecoin': 'BNB/USDT',
        'solana': 'SOL/USDT',
        'cardano': 'ADA/USDT',
        'avalanche-2': 'AVAX/USDT',
        'chainlink': 'LINK/USDT',
        'polkadot': 'DOT/USDT',
        'uniswap': 'UNI/USDT',
        'ripple': 'XRP/USDT',
        'stellar': 'XLM/USDT',
        'litecoin': 'LTC/USDT',
        'polygon': 'MATIC/USDT',
        'cosmos': 'ATOM/USDT',
        'algorand': 'ALGO/USDT'
    }
    
    print("\n" + "="*80)
    print("市场数据真实性对比报告")
    print("="*80)
    print(f"对比时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"真实数据源: CoinGecko API")
    print(f"系统数据源: 本地交易API")
    print("-"*80)
    
    discrepancies = []
    
    for coin_id, symbol in coin_mapping.items():
        if coin_id in real_data and symbol in system_data.get('data', {}):
            real_price = real_data[coin_id]['usd']
            system_price = system_data['data'][symbol]['price']
            
            # 计算价格差异百分比
            diff_percent = abs(real_price - system_price) / real_price * 100
            
            print(f"\n{symbol}:")
            print(f"  真实价格: ${real_price:,.2f}")
            print(f"  系统价格: ${system_price:,.2f}")
            print(f"  差异: {diff_percent:.2f}%")
            
            if diff_percent > 5:  # 差异超过5%认为是重大问题
                discrepancies.append({
                    'symbol': symbol,
                    'real_price': real_price,
                    'system_price': system_price,
                    'diff_percent': diff_percent
                })
    
    print("\n" + "-"*80)
    print(f"发现 {len(discrepancies)} 个重大价格差异 (超过5%)")
    
    if discrepancies:
        print("\n重大差异明细:")
        for item in discrepancies:
            print(f"  {item['symbol']}: 真实${item['real_price']:,.2f} vs 系统${item['system_price']:,.2f} (差异{item['diff_percent']:.2f}%)")
    else:
        print("未发现重大价格差异，数据基本一致")
    
    print("\n" + "="*80)

if __name__ == "__main__":
    compare_prices()