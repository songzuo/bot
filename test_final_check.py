"""
最终检查margin_used修复
"""

import sys
sys.path.append('.')

from web_data_processor import prepare_dashboard_data
from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService

def test_final():
    """最终检查"""
    print("Final check...")

    try:
        trading_engine = IntelligentTradingEngine()
        data_service = IntelligentRealDataService()

        # 这是关键测试点
        dashboard_data = prepare_dashboard_data(data_service, trading_engine)

        stats = dashboard_data['stats']
        print("Stats keys:", list(stats.keys()))

        # 检查关键字段
        required_fields = [
            'account_balance', 'available_balance', 'margin_used',
            'total_pnl', 'unrealized_pnl', 'is_trading_running'
        ]

        missing_fields = []
        for field in required_fields:
            if field not in stats:
                missing_fields.append(field)

        if missing_fields:
            print("Missing fields:", missing_fields)
            return False
        else:
            print("All required fields present!")
            print("margin_used value:", stats['margin_used'])
            return True

    except Exception as e:
        print("Error:", str(e))
        return False

if __name__ == "__main__":
    success = test_final()
    print("TEST RESULT:", "SUCCESS" if success else "FAILED")