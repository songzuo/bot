"""
测试实际的用户行为
"""

def simulate_user_click():
    """模拟用户点击交易流水Tab的完整流程"""
    print("模拟用户点击交易流水Tab...")

    # 模拟修复前的HTML结构
    print("\n修复前的Tab按钮:")
    print('<button class="tab" onclick="showTab(\'transactions\')" data-tab="transactions">交易流水</button>')

    # 模拟点击事件的执行顺序
    print("\n点击时执行顺序（修复前）:")
    print("1. onclick事件触发: showTab('transactions')")
    print("2. addEventListener事件触发:")
    print("   a. showTab('transactions')")
    print("   b. loadTransactionsPage(1)")

    print("\n问题分析:")
    print("- showTab被调用了2次（虽然重复但不影响数据）")
    print("- loadTransactionsPage(1)被调用了1次")
    print("- 理论上数据只应该加载一次...")

    print("\n可能的其他原因:")
    print("1. 页面加载时是否自动调用了loadTransactionsPage?")
    print("2. 是否有定时器在重复调用?")
    print("3. loadTransactionsPage函数内部是否有问题?")

    # 让我们检查是否有自动加载
    print("\n检查页面自动加载...")

    # 模拟页面加载时的代码执行
    auto_load_calls = []

    # 检查DOMContentLoaded
    print("DOMContentLoaded事件中:")
    # 这里只是添加事件监听器，不调用数据加载

    # 检查是否有其他自动加载
    print("其他自动加载检查:")
    # 看看是否有setTimeout等

    print("结论: 需要进一步检查实际代码执行流程")

if __name__ == "__main__":
    simulate_user_click()