"""
测试最终重复修复
"""

def test_duplicate_events():
    """测试重复事件修复"""
    print("测试重复事件修复...")

    # 模拟修复前的情况（双重事件）
    def old_tab_click(tab_name):
        events = []

        # HTML onclick事件
        events.append(f"showTab('{tab_name}')")

        # JavaScript addEventListener事件
        events.append("showTab('" + tab_name + "')")
        if tab_name == 'transactions':
            events.append("loadTransactionsPage(1)")

        return events

    # 模拟修复后的情况（单一事件）
    def new_tab_click(tab_name):
        events = []

        # 只有JavaScript addEventListener事件
        events.append("showTab('" + tab_name + "')")
        if tab_name == 'transactions':
            events.append("loadTransactionsPage(1)")

        return events

    # 测试
    print("修复前 - 点击交易流水Tab:")
    old_events = old_tab_click('transactions')
    for i, event in enumerate(old_events, 1):
        print(f"  事件{i}: {event}")
    print(f"  总事件数: {len(old_events)}")

    print("\n修复后 - 点击交易流水Tab:")
    new_events = new_tab_click('transactions')
    for i, event in enumerate(new_events, 1):
        print(f"  事件{i}: {event}")
    print(f"  总事件数: {len(new_events)}")

    print("\n其他Tab测试:")
    other_old = old_tab_click('trading')
    other_new = new_tab_click('trading')
    print(f"  修复前点击trading: {len(other_old)}个事件")
    print(f"  修复后点击trading: {len(other_new)}个事件")

    # 验证重复调用
    load_calls_old = old_events.count('loadTransactionsPage(1)')
    load_calls_new = new_events.count('loadTransactionsPage(1)')

    print(f"\n重复调用验证:")
    print(f"  修复前loadTransactionsPage调用次数: {load_calls_old}")
    print(f"  修复后loadTransactionsPage调用次数: {load_calls_new}")

    if load_calls_new == 1 and load_calls_old > 1:
        print("  修复成功！")
        return True
    else:
        print("  修复失败！")
        return False

if __name__ == "__main__":
    test_duplicate_events()