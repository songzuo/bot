"""
测试分页逻辑
"""
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_pagination_logic():
    print("=== 测试分页逻辑 ===")
    
    # 模拟交易历史数据
    trading_history = []
    for i in range(10):
        trading_history.append({
            'id': i,
            'data': f'Trade {i}'
        })
    
    total_trades = len(trading_history)
    print(f"总交易记录数: {total_trades}")
    
    # 测试不同页面的分页逻辑
    for page in range(1, 5):
        limit = 3
        offset = (page - 1) * limit
        
        print(f"\n--- 第{page}页 ---")
        print(f"offset: {offset}, limit: {limit}")
        
        # 当前的分页逻辑
        start_idx = max(0, total_trades - offset - limit)
        end_idx = max(0, total_trades - offset)
        history = trading_history[start_idx:end_idx]
        
        print(f"start_idx: {start_idx}, end_idx: {end_idx}")
        print(f"返回记录数: {len(history)}")
        for item in history:
            print(f"  {item}")
    
    print("\n=== 测试完成 ===")

if __name__ == "__main__":
    test_pagination_logic()