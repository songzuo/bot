"""
分析交易数据一致性
"""

import requests
import time
import json

def analyze_trading_data():
    """分析交易数据"""
    try:
        # 获取交易历史
        response = requests.get('http://127.0.0.1:8081/api/v1/trading/history?limit=1000')
        data = response.json()

        if not data['success']:
            print('❌ API调用失败')
            return

        history = data['data']['history']
        positions = data['data']['current_positions']

        # 统计开仓和平仓
        open_count = sum(1 for trade in history if trade.get('action') == 'open_position')
        close_count = sum(1 for trade in history if trade.get('action') == 'close_position')

        print('=== 交易数据分析 ===')
        print(f'总交易记录: {len(history)}')
        print(f'开仓记录: {open_count}')
        print(f'平仓记录: {close_count}')
        print(f'当前持仓: {positions}')
        print(f'理论持仓: {open_count - close_count}')
        print(f'数据一致性: {"✅ 一致" if (open_count - close_count) == positions else "❌ 不一致"}')

        # 检查时间戳
        print('\n=== 时间戳检查 ===')
        if history:
            print('前5笔交易:')
            for i, trade in enumerate(history[:5]):
                action = trade.get('action', 'N/A')
                symbol = trade.get('symbol', 'N/A')
                timestamp = trade.get('timestamp', 'N/A')
                print(f'  {i+1}. {action} {symbol} - 时间戳: {timestamp}')

                if timestamp != 'N/A':
                    time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(timestamp))
                    print(f'      转换时间: {time_str}')

        # 分析盈亏计算
        print('\n=== 盈亏分析 ===')
        total_pnl = sum(trade.get('pnl', 0) for trade in history if trade.get('action') == 'close_position')
        print(f'总已实现盈亏: ${total_pnl:,.2f}')

        # 检查平仓价格逻辑
        print('\n=== 平仓逻辑检查 ===')
        for i, trade in enumerate(history[:5]):
            if trade.get('action') == 'close_position':
                entry_price = trade.get('entry_price', 0)
                exit_price = trade.get('price', 0)  # 注意：这里用的是price字段
                pnl = trade.get('pnl', 0)
                print(f'  {trade.get("symbol")} {trade.get("side")}')
                print(f'    开仓价: ${entry_price}')
                print(f'    平仓价: ${exit_price}')
                print(f'    记录盈亏: ${pnl:,.2f}')

    except Exception as e:
        print(f'❌ 分析错误: {e}')

if __name__ == "__main__":
    analyze_trading_data()