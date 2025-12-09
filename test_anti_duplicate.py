"""
测试防重复调用机制
"""

def test_anti_duplicate():
    """测试防重复调用机制"""
    print("测试防重复调用机制...")

    # 模拟全局状态
    isLoadingTransactions = False

    def simulate_loadTransactionsPage():
        nonlocal isLoadingTransactions

        print(f"调用函数时 isLoadingTransactions = {isLoadingTransactions}")

        # 防重复检查
        if isLoadingTransactions:
            print("  ❌ 重复调用被阻止")
            return False

        # 设置标志
        isLoadingTransactions = True
        print("  ✅ 开始加载，设置标志为 True")

        # 模拟异步操作
        import time
        time.sleep(0.1)  # 模拟网络请求

        # 清除标志
        isLoadingTransactions = False
        print("  ✅ 加载完成，清除标志为 False")
        return True

    # 测试场景1：正常调用
    print("\n场景1：正常单次调用")
    result1 = simulate_loadTransactionsPage()
    print(f"结果: {'成功' if result1 else '失败'}")

    # 测试场景2：快速连续调用（模拟重复点击）
    print("\n场景2：快速连续调用（模拟重复点击）")
    import threading

    def concurrent_call():
        return simulate_loadTransactionsPage()

    # 启动两个并发调用
    thread1 = threading.Thread(target=concurrent_call)
    thread2 = threading.Thread(target=concurrent_call)

    thread1.start()
    thread2.start()

    thread1.join()
    thread2.join()

    print("并发调用测试完成")

    # 测试场景3：序列调用
    print("\n场景3：序列调用")
    result2 = simulate_loadTransactionsPage()
    result3 = simulate_loadTransactionsPage()
    print(f"第一次: {'成功' if result2 else '失败'}")
    print(f"第二次: {'成功' if result3 else '失败'}")

    print("\n=== 测试总结 ===")
    print("防重复机制应该能阻止并发调用，但允许序列调用")

if __name__ == "__main__":
    test_anti_duplicate()