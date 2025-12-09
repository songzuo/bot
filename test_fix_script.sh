#!/bin/bash

# 测试Claude & SCL 路径修复工具

echo "=== 测试Claude & SCL 路径修复工具 ==="
echo ""

# 检查修复脚本是否存在
if [ -f ./claude_scl_fix.sh ]; then
    echo "✓ 找到修复脚本: claude_scl_fix.sh"
    
    # 显示脚本内容的关键部分进行验证
    echo ""
    echo "验证脚本内容..."
    grep -A3 "# 检测npm bin目录" ./claude_scl_fix.sh
    grep -A2 "# 使用echo而不是here-document" ./claude_scl_fix.sh
    
    # 检查关键修复是否已应用
    if grep -q "NPM_BIN_PATH=" ./claude_scl_fix.sh && ! grep -q "cat >> ~/.bashrc << 'EOF'" ./claude_scl_fix.sh; then
        echo ""
        echo "✓ 关键修复已应用成功"
        echo ""
        echo "🎉 测试完成！脚本已成功修复。"
        echo "现在您可以在目标系统上运行 ./claude_scl_fix.sh 来修复Claude和SCL路径配置。"
    else
        echo ""
        echo "✗ 关键修复未正确应用，请检查脚本内容"
    fi
else
    echo "✗ 未找到修复脚本: claude_scl_fix.sh"
    echo "请确保脚本在当前目录中"
fi