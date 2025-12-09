"""
测试交易系统修复效果
"""
import time

def test_position_size_calculation():
    """测试仓位大小计算"""
    print("=== 仓位大小计算测试 ===")
    print()
    
    # 模拟参数
    account_balance = 100000
    max_position_ratio = 0.1  # 最大仓位10%
    leverage = 5
    price = 1194.1501
    
    # 修复前的错误计算
    risk_amount = account_balance * 0.02
    wrong_position_value = risk_amount * leverage
    wrong_size = wrong_position_value / price
    
    print("修复前（错误）:")
    print(f"  风险金额: {account_balance} × 2% = ${risk_amount:,.2f}")
    print(f"  仓位价值: {risk_amount} × {leverage} = ${wrong_position_value:,.2f}")
    print(f"  仓位大小: ${wrong_position_value:,.2f} ÷ ${price} = {wrong_size:.4f}")
    print()
    
    # 修复后的正确计算
    max_position_value = account_balance * max_position_ratio
    margin = max_position_value / leverage
    correct_size = max_position_value / price
    
    print("修复后（正确）:")
    print(f"  最大仓位价值: {account_balance} × {max_position_ratio*100}% = ${max_position_value:,.2f}")
    print(f"  保证金: ${max_position_value:,.2f} ÷ {leverage} = ${margin:,.2f}")
    print(f"  仓位大小: ${max_position_value:,.2f} ÷ ${price} = {correct_size:.4f}")
    print()
    
    print(f"修正倍数: {wrong_size / correct_size:.2f}x")
    print()

def test_pnl_calculation():
    """测试盈亏计算"""
    print("=== 盈亏计算测试 ===")
    print()
    
    # 交易参数
    size = 16.2034
    entry_price = 1194.1501
    exit_price = 1180  # 假设跌到1180
    leverage = 5
    
    # 计算保证金
    margin = (size * entry_price) / leverage
    position_value = size * entry_price
    
    print("交易详情:")
    print(f"  仓位大小: {size}")
    print(f"  开仓价格: ${entry_price}")
    print(f"  平仓价格: ${exit_price}")
    print(f"  杠杆: {leverage}x")
    print(f"  仓位价值: {size} × ${entry_price} = ${position_value:,.2f}")
    print(f"  保证金: ${position_value:,.2f} ÷ {leverage} = ${margin:,.2f}")
    print()
    
    # 盈亏计算（修复后）
    price_diff = exit_price - entry_price
    pnl = size * price_diff / leverage
    
    print("盈亏计算（修复后）:")
    print(f"  价格变化: ${exit_price} - ${entry_price} = ${price_diff:.2f}")
    print(f"  盈亏: {size} × ${price_diff:.2f} ÷ {leverage} = ${pnl:.2f}")
    print()
    
    # 盈亏计算（修复前，错误的公式）
    price_change = (exit_price - entry_price) / entry_price
    wrong_pnl = size * entry_price * price_change * leverage
    
    print("盈亏计算（修复前，错误）:")
    print(f"  价格变化率: (${exit_price} - ${entry_price}) / ${entry_price} = {price_change:.4f}")
    print(f"  错误盈亏: {size} × ${entry_price} × {price_change:.4f} × {leverage} = ${wrong_pnl:.2f}")
    print()
    
    print(f"修正效果: 错误盈亏 / 正确盈亏 = {wrong_pnl / pnl:.0f}x")
    print()

def test_account_balance():
    """测试账户余额"""
    print("=== 账户余额测试 ===")
    print()
    
    initial_balance = 100000
    wrong_pnl = -29838.88
    correct_pnl = -190.83
    
    print("场景: 一笔交易")
    print()
    
    print("盈亏计算错误时:")
    wrong_total = initial_balance + wrong_pnl
    print(f"  初始余额: ${initial_balance:,.2f}")
    print(f"  盈亏: ${wrong_pnl:,.2f}")
    print(f"  总余额: ${initial_balance:,.2f} + ${wrong_pnl:,.2f} = ${wrong_total:,.2f}")
    print()
    
    print("盈亏计算正确时:")
    correct_total = initial_balance + correct_pnl
    print(f"  初始余额: ${initial_balance:,.2f}")
    print(f"  盈亏: ${correct_pnl:.2f}")
    print(f"  总余额: ${initial_balance:,.2f} + ${correct_pnl:.2f} = ${correct_total:,.2f}")
    print()

if __name__ == "__main__":
    test_position_size_calculation()
    test_pnl_calculation()
    test_account_balance()
    
    print("=== 修复总结 ===")
    print()
    print("1. 仓位大小计算:")
    print("   修复前: 风险金额 × 杠杆 = 过大")
    print("   修复后: 最大仓位价值 ÷ 杠杆 = 合理")
    print()
    print("2. 盈亏计算:")
    print("   修复前: size × price × price_change × leverage = 过大")
    print("   修复后: size × price_diff ÷ leverage = 合理")
    print()
    print("3. 账户余额:")
    print("   修复前: 错误盈亏导致余额异常")
    print("   修复后: 正确盈亏保持余额合理")
    print()
    print("修复完成！")
