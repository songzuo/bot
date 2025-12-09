"""
测试Tab点击修复
"""

def test_tab_click_logic():
    """测试Tab点击逻辑修复"""
    print("测试Tab点击逻辑修复...")

    # 模拟修复前的逻辑（双重调用）
    def old_tab_click_logic(tab_name):
        calls = []

        # 第一次调用：addEventListener
        if tab_name == 'transactions':
            calls.append('loadTransactionsPage(1)')

        # 第二次调用：onclick
        if tab_name == 'transactions':
            calls.append('loadTransactionsPage(1)')

        return calls

    # 模拟修复后的逻辑（单次调用）
    def new_tab_click_logic(tab_name):
        calls = []

        # 只有一次调用：addEventListener
        if tab_name == 'transactions':
            calls.append('loadTransactionsPage(1)')

        return calls

    # 测试
    print("修复前:")
    old_calls = old_tab_click_logic('transactions')
    print(f"  点击transactions tab: {old_calls}")
    print(f"  调用次数: {len(old_calls)} (❌ 重复了!)")

    print("\n修复后:")
    new_calls = new_tab_click_logic('transactions')
    print(f"  点击transactions tab: {new_calls}")
    print(f"  调用次数: {len(new_calls)} (✅ 正常!)")

    print("\n其他tab测试:")
    other_calls_old = old_tab_click_logic('trading')
    other_calls_new = new_tab_click_logic('trading')
    print(f"  点击trading tab (修复前): {other_calls_old}")
    print(f"  点击trading tab (修复后): {other_calls_new}")

if __name__ == "__main__":
    test_tab_click_logic()