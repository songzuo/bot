"""
简单测试dashboard功能
"""

import sys
import os
sys.path.append('.')

from flask import Flask, render_template_string
from web_data_processor import prepare_dashboard_data
from trading_engine import IntelligentTradingEngine
from data_service import IntelligentRealDataService
from jinja2 import Template

def test_dashboard_template():
    """测试dashboard模板渲染"""
    print("开始测试dashboard模板渲染...")

    try:
        # 创建实例
        trading_engine = IntelligentTradingEngine()
        data_service = IntelligentRealDataService()

        # 准备数据
        dashboard_data = prepare_dashboard_data(data_service, trading_engine)

        # 读取模板文件
        with open('templates/dashboard.html', 'r', encoding='utf-8') as f:
            template_content = f.read()

        # 检查模板中使用的字段
        template = Template(template_content)

        # 尝试渲染模板
        rendered = template.render(**dashboard_data, now="2025-11-04 18:42:00")

        print("✅ Dashboard模板渲染成功！")
        print("✅ margin_used字段没有报错！")

        # 检查是否包含margin_used的内容
        if 'margin_used' in rendered:
            print("✅ margin_used字段成功渲染到页面中！")

        return True

    except Exception as e:
        print(f"❌ Dashboard渲染失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_dashboard_template()