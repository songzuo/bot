"""
测试HTML分页修复效果
"""

def test_html_fix():
    """测试HTML修复的逻辑"""
    print("测试HTML分页修复...")

    # 模拟修复前的逻辑
    def old_load_logic(page, tbody_data):
        """旧的加载逻辑（有重复问题）"""
        if page == 1:
            tbody_data.clear()

        # 添加新数据
        new_data = [f"Page{page}-Item{i}" for i in range(3)]
        tbody_data.extend(new_data)

        # 添加"加载更多"按钮（不检查是否已存在）
        tbody_data.append(f"LOAD_MORE_BUTTON_Page{page}")

        return tbody_data

    # 模拟修复后的逻辑
    def new_load_logic(page, tbody_data):
        """新的加载逻辑（无重复问题）"""
        if page == 1:
            tbody_data.clear()

        # 艹！先移除已存在的"加载更多"按钮
        tbody_data[:] = [item for item in tbody_data if not str(item).startswith("LOAD_MORE_BUTTON_")]

        # 添加新数据
        new_data = [f"Page{page}-Item{i}" for i in range(3)]
        tbody_data.extend(new_data)

        # 如果还有更多数据，添加"加载更多"按钮
        tbody_data.append(f"LOAD_MORE_BUTTON_Page{page}")

        return tbody_data

    print("测试修复前的逻辑（应该有重复按钮）:")
    old_data = []
    for page in [1, 2]:
        result = old_load_logic(page, old_data)
        print(f"  第{page}页后: {result}")
        load_more_count = sum(1 for item in result if str(item).startswith("LOAD_MORE_BUTTON_"))
        print(f"  加载更多按钮数量: {load_more_count}")

    print("\n测试修复后的逻辑（应该无重复按钮）:")
    new_data = []
    for page in [1, 2]:
        result = new_load_logic(page, new_data)
        print(f"  第{page}页后: {result}")
        load_more_count = sum(1 for item in result if str(item).startswith("LOAD_MORE_BUTTON_"))
        print(f"  加载更多按钮数量: {load_more_count}")

    print("\n修复效果:")
    print("- 修复前: 每次加载都会累积'加载更多'按钮")
    print("- 修复后: 每次加载前先移除旧的'加载更多'按钮")

if __name__ == "__main__":
    test_html_fix()