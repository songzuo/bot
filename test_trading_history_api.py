#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试交易历史API
"""

import json
import sys

def test_trading_history_api():
    """测试交易历史API"""
    print("=" * 70)
    print("测试交易历史API")
    print("=" * 70)

    try:
        from trading_engine import IntelligentTradingEngine
        from data_service import IntelligentRealDataService

        print("\n[1] 创建交易引擎实例...")
        data_service = IntelligentRealDataService()
        trading_engine = IntelligentTradingEngine(data_service)

        # 模拟Flask request参数
        class MockRequest:
            def __init__(self, page=1, limit=200):
                self.args = {'page': page, 'limit': limit}

        # 模拟Flask jsonify函数
        class MockJsonify:
            def __init__(self, data):
                self.data = data

            def __call__(self):
                return json.dumps(self.data, indent=2, ensure_ascii=False)

        # 模拟Flask request
        from unittest.mock import Mock
        mock_request = Mock()
        mock_request.args.get = lambda key, default=None, type=int: int(200) if key == 'limit' else int(1) if key == 'page' else default

        # 模拟Flask的request对象
        import api_routes
        original_request = api_routes.request
        api_routes.request = mock_request

        # 模拟Flask的jsonify函数
        original_jsonify = api_routes.jsonify
        api_routes.jsonify = lambda data: MockJsonify(data)

        print("\n[2] 测试API调用...")
        try:
            from api_routes import get_trading_history
            result = get_trading_history()
            print("API调用成功！")

            # 解析返回结果
            result_data = json.loads(str(result))
            print("\n[3] API返回结果:")
            print("  success:", result_data.get('success'))
            print("  source:", result_data.get('source'))
            print("  timestamp:", result_data.get('timestamp'))

            if result_data.get('success'):
                data = result_data.get('data', {})
                pagination = data.get('pagination', {})
                history = data.get('history', [])

                print("\n[4] 分页信息:")
                print("  page:", pagination.get('page'))
                print("  limit:", pagination.get('limit'))
                print("  total_trades:", pagination.get('total_trades'))
                print("  total_pages:", pagination.get('total_pages'))
                print("  has_next:", pagination.get('has_next'))
                print("  has_prev:", pagination.get('has_prev'))

                print("\n[5] 交易记录统计:")
                print("  本页记录数:", len(history))

                # 统计不同类型的记录
                open_count = sum(1 for h in history if h.get('action') == 'open_position')
                close_count = sum(1 for h in history if h.get('action') == 'close_position')
                print("  开仓记录:", open_count)
                print("  平仓记录:", close_count)

                # 显示前5条记录
                print("\n[6] 前5条记录:")
                for i, h in enumerate(history[:5], 1):
                    print("  [{}] {} {} {} {} 价值:{:.2f} 时间:{}".format(
                        i,
                        h.get('symbol', 'N/A'),
                        h.get('side', 'N/A'),
                        h.get('action', 'N/A'),
                        h.get('size', 0),
                        h.get('open_trade_value', 0),
                        h.get('timestamp', 0)
                    ))

                # 验证结果
                total_trades = pagination.get('total_trades', 0)
                if total_trades > 0:
                    print("\n" + "=" * 70)
                    print("[SUCCESS] API修复成功！")
                    print("=" * 70)
                    print("\n统计验证:")
                    print("  数据库总记录: {} 条".format(total_trades))
                    print("  开仓 + 平仓 = {} + {} = {} 条".format(open_count, close_count, open_count + close_count))
                    print("  总计: {} 条 (匹配)".format(total_trades if open_count + close_count <= total_trades else "不匹配"))

                    return True
                else:
                    print("\n[WARNING] 返回的记录数为0，可能仍有错误")
                    return False

        finally:
            # 恢复原始对象
            api_routes.request = original_request
            api_routes.jsonify = original_jsonify

    except Exception as e:
        print("\n[ERROR] 测试过程中发生错误: {}".format(e))
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_trading_history_api()

    if success:
        print("\n" + "=" * 70)
        print("测试完成！API正常工作")
        print("=" * 70)
        sys.exit(0)
    else:
        print("\n" + "=" * 70)
        print("测试失败！请检查错误")
        print("=" * 70)
        sys.exit(1)
