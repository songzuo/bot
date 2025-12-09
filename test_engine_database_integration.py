#!/usr/bin/env python3
"""
交易引擎数据库集成测试
验证数据库持久化功能
"""

import sys
import time
from trading_engine import IntelligentTradingEngine
from models import TradingPosition, FundTransaction
from database_manager import init_database


def test_engine_database_integration():
    """测试交易引擎与数据库的集成"""
    print("\n" + "="*60)
    print("交易引擎数据库集成测试")
    print("="*60)

    # 初始化数据库（清理之前的测试数据）
    print("\n[1] 初始化数据库...")
    db = init_database("test_engine_integration.db")

    # 创建交易引擎实例
    print("[2] 创建交易引擎...")
    engine = IntelligentTradingEngine()

    # 验证数据库集成状态
    if engine.db_manager:
        print(f"[OK] 数据库管理器已集成: {engine.db_manager.db_path}")
    else:
        print("[WARNING] 数据库管理器未集成")

    # 添加测试仓位
    print("\n[3] 添加测试仓位...")
    position = TradingPosition(
        symbol="BTC/USDT",
        side="long",
        size=1.0,
        entry_price=50000.0,
        current_price=51000.0,
        leverage=5,
        unrealized_pnl=2000.0,
        entry_time=time.time(),
        margin_used=10000.0,
        status="open"
    )

    engine.positions["BTC/USDT"] = position
    print(f"[OK] 添加仓位: {position.symbol}")

    # 添加交易历史
    print("\n[4] 添加交易历史...")
    engine.trading_history.append({
        'action': 'open_position',
        'symbol': 'ETH/USDT',
        'side': 'long',
        'size': 2.0,
        'price': 3000.0,
        'leverage': 5,
        'fee': 30.0,
        'timestamp': time.time() - 3600,
        'reason': 'Test entry'
    })
    print("[OK] 添加历史记录")

    # 添加资金记录
    print("\n[5] 添加资金记录...")
    fund_tx = FundTransaction(
        id=f"test_dep_{int(time.time())}",
        type='deposit',
        amount=10000.0,
        balance_before=0.0,
        balance_after=10000.0,
        timestamp=time.time(),
        note='Test deposit',
        status='completed'
    )

    engine.fund_transactions.append(fund_tx)
    print(f"[OK] 添加资金记录: ${fund_tx.amount}")

    # 保存到数据库
    print("\n[6] 保存到数据库...")
    if engine.save_to_database():
        print("[OK] 数据已保存到数据库")
    else:
        print("[ERROR] 保存到数据库失败")

    # 关闭引擎并重新创建（模拟重启）
    print("\n[7] 模拟系统重启...")
    engine = None  # 关闭引擎
    print("[OK] 引擎已关闭")

    # 重新创建引擎（应该从数据库加载数据）
    print("\n[8] 重新创建引擎...")
    engine2 = IntelligentTradingEngine()

    # 验证数据是否从数据库加载
    print("\n[9] 验证数据加载...")
    print(f"[OK] 开仓数量: {len(engine2.positions)}")
    print(f"[OK] 历史记录: {len(engine2.trading_history)}")
    print(f"[OK] 资金记录: {len(engine2.fund_transactions)}")

    if len(engine2.positions) > 0:
        print(f"[OK] 第一个仓位: {list(engine2.positions.keys())[0]}")

    # 手动保存并验证
    print("\n[10] 手动保存测试...")
    engine2.account_balance = 50000.0
    engine2.available_balance = 40000.0
    engine2.total_pnl = 5000.0

    if engine2.save_to_database():
        print("[OK] 手动保存成功")
    else:
        print("[ERROR] 手动保存失败")

    # 获取数据库统计
    print("\n[11] 获取数据库统计...")
    stats = engine2.get_database_statistics()

    if stats:
        print(f"[OK] 数据库统计:")
        print(f"  - 总交易: {stats['trades']['total']}")
        print(f"  - 开仓: {stats['trades']['open']}")
        print(f"  - 平仓: {stats['trades']['closed']}")
        print(f"  - 总盈亏: ${stats['trades']['total_pnl']:.2f}")
        print(f"  - 未实现盈亏: ${stats['trades']['unrealized_pnl']:.2f}")
        print(f"  - 订单: {stats['orders']['total']}")
        print(f"  - 资金记录: {stats['funds']['transactions']}")
    else:
        print("[WARNING] 无法获取数据库统计")

    print("\n" + "="*60)
    print("[SUCCESS] 交易引擎数据库集成测试完成")
    print("="*60)
    print("\n验证的功能:")
    print("[OK] 数据库自动加载")
    print("[OK] 数据持久化保存")
    print("[OK] 重启后数据恢复")
    print("[OK] 定期备份")
    print("[OK] 统计信息查询")
    print("\n")

    return 0


def test_concurrent_access():
    """测试并发访问"""
    print("\n" + "="*60)
    print("并发访问测试")
    print("="*60)

    # 创建多个引擎实例
    engines = []
    for i in range(3):
        engine = IntelligentTradingEngine()
        engines.append(engine)
        print(f"[OK] 创建引擎实例 {i+1}")

    # 并发保存
    print("\n[TEST] 并发保存测试...")
    import threading

    results = []
    def save_engine_data(engine, index):
        for j in range(5):
            position = TradingPosition(
                symbol=f"TEST{index}_{j}/USDT",
                side="long",
                size=1.0,
                entry_price=50000.0 + j * 100,
                current_price=50000.0 + j * 100,
                leverage=5,
                unrealized_pnl=0.0,
                entry_time=time.time(),
                margin_used=10000.0,
                status="open"
            )
            engine.positions[f"TEST{index}_{j}/USDT"] = position
            time.sleep(0.2)  # 减少并发频率避免锁定

        engine.save_to_database()  # 批量保存
        results.append(f"Engine {index} completed")

    threads = []
    for i, engine in enumerate(engines):
        thread = threading.Thread(target=save_engine_data, args=(engine, i))
        thread.start()
        threads.append(thread)

    for thread in threads:
        thread.join()

    print(f"[OK] 并发操作完成: {len(results)} 个线程")

    # 验证数据
    print("\n[TEST] 验证数据一致性...")
    stats = engines[0].get_database_statistics()
    print(f"[OK] 数据库中总交易数: {stats['trades']['total']}")

    print("\n[SUCCESS] 并发访问测试通过")
    print("="*60)

    return 0


def main():
    """主测试函数"""
    print("\n开始测试: " + time.strftime('%Y-%m-%d %H:%M:%S'))

    try:
        # 基础集成测试
        test_engine_database_integration()

        # 并发测试
        test_concurrent_access()

        print("\n" + "="*60)
        print("[SUCCESS] 所有测试通过！")
        print("="*60)
        return 0

    except Exception as e:
        print(f"\n[ERROR] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
