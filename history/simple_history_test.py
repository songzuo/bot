#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简化版历史价格测试脚本
将结果写入文件以查看输出
"""

import sys
import json
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
sys.path.append('.')

try:
    from src.core.advanced_price_fetcher import AdvancedPriceFetcher
    from src.core.failover_strategy import FailoverStrategy
    from src.core.price_validator import PriceValidator
    from src.utils.exceptions import AllSourcesFailedError
    print("模块导入成功")
except Exception as e:
    with open('test_error.log', 'w') as f:
        f.write(f"模块导入失败: {str(e)}")
    sys.exit(1)

# 初始化组件
fetcher = AdvancedPriceFetcher()
validator = PriceValidator()
failover = FailoverStrategy(fetcher, validator)

# 准备数据
symbols = ['BTC/USDT', 'ETH/USDT']
end_date = datetime.now()
start_date = end_date - timedelta(days=7)
start_date_str = start_date.strftime('%Y-%m-%d')
end_date_str = end_date.strftime('%Y-%m-%d')

results = {
    'timestamp': datetime.now().isoformat(),
    'time_range': {'start': start_date_str, 'end': end_date_str},
    'results': {}
}

# 测试每个交易对
for symbol in symbols:
    try:
        result = failover.get_historical_low_price(
            symbol=symbol,
            start_date=start_date_str,
            end_date=end_date_str
        )
        results['results'][symbol] = {
            'success': True,
            'data': result
        }
        print(f"成功获取 {symbol} 数据")
    except AllSourcesFailedError as e:
        results['results'][symbol] = {
            'success': False,
            'error_type': 'AllSourcesFailed',
            'message': str(e),
            'source_errors': getattr(e, 'source_errors', {})
        }
        print(f"所有数据源失败: {symbol}")
    except Exception as e:
        results['results'][symbol] = {
            'success': False,
            'error_type': 'Unknown',
            'message': str(e)
        }
        print(f"未知错误: {symbol}")

# 保存结果到文件
with open('history_test_results.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print("测试完成，结果已保存到 history_test_results.json")