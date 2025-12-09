"""
简单测试分页修复逻辑
"""

def test_pagination_logic():
    """测试分页逻辑是否正确"""
    print("测试分页逻辑...")

    # 模拟50条数据，索引0-49（0是最新，49是最旧）
    total_trades = 50
    limit = 10

    print(f"总交易数: {total_trades}, 每页显示: {limit}")

    for page in [1, 2, 3, 4, 5]:
        offset = (page - 1) * limit

        # 当前的分页算法
        start_idx = max(0, total_trades - offset - limit)
        end_idx = max(0, total_trades - offset)

        print(f"\n第{page}页 (offset={offset}):")
        print(f"  数据范围: {start_idx} - {end_idx}")
        print(f"  返回条数: {end_idx - start_idx}")

        # 模拟数据索引（从最新到最旧）
        if end_idx > start_idx:
            data_indices = list(range(start_idx, end_idx))
            print(f"  数据索引: {data_indices}")

            # 检查是否有重复
            if page > 1:
                prev_offset = (page - 2) * limit
                prev_start = max(0, total_trades - prev_offset - limit)
                prev_end = max(0, total_trades - prev_offset)
                prev_indices = set(range(prev_start, prev_end))
                current_indices = set(data_indices)
                overlap = prev_indices.intersection(current_indices)
                if overlap:
                    print(f"  发现重复数据: {overlap}")
                else:
                    print(f"  无重复数据")

if __name__ == "__main__":
    test_pagination_logic()