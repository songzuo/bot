"""
测试margin_used修复
"""

import sys
import os
sys.path.append('.')

from web_data_processor import prepare_dashboard_data
from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

def test_margin_used_fix():
    """测试margin_used字段是否存在"""
    print("测试margin_used修复...")

    # 创建实例（简化测试）
    try:
        trading_engine = IntelligentTradingEngine()
        data_service = IntelligentRealDataService()

        # 获取dashboard数据
        dashboard_data = prepare_dashboard_data(data_service, trading_engine)

        # 检查stats中是否有margin_used字段
        stats = dashboard_data.get('stats', {})

        print(f"stats字段: {list(stats.keys())}")

        if 'margin_used' in stats:
            print("margin_used字段修复成功！")
            print(f"margin_used值: {stats['margin_used']}")
            return True
        else:
            print("margin_used字段仍然缺失！")
            return False

    except Exception as e:
        print(f"测试失败: {e}")
        return False

if __name__ == "__main__":
    test_margin_used_fix()