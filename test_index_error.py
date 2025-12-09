#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试index函数以获取详细错误信息"""

import sys
import traceback
import os

# 确保当前目录在路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 初始化系统
from integrated_server import initialize_system, data_service, trading_engine, create_app
from integrated_server import prepare_dashboard_data

def test_dashboard_data():
    """测试仪表板数据准备"""
    print("="*80)
    print("测试 prepare_dashboard_data 函数")
    print("="*80)

    try:
        # 确保系统已初始化
        if not data_service or not trading_engine:
            print("系统未初始化，正在初始化...")
            initialize_system()

        # 调用 prepare_dashboard_data
        print(f"\n数据服务实例: {id(data_service)}")
        print(f"交易引擎实例: {id(trading_engine)}")

        dashboard_data = prepare_dashboard_data(data_service, trading_engine)

        print(f"\n返回的数据键: {list(dashboard_data.keys())}")

        if 'stats' in dashboard_data:
            print(f"\nstats 变量类型: {type(dashboard_data['stats'])}")
            print(f"stats 键: {list(dashboard_data['stats'].keys())}")
            print(f"stats 值: {dashboard_data['stats']}")
        else:
            print("\n❌ 错误：没有找到 'stats' 键！")

        if 'account_data' in dashboard_data:
            print(f"\naccount_data 变量类型: {type(dashboard_data['account_data'])}")
            print(f"account_data 键: {list(dashboard_data['account_data'].keys())}")
        else:
            print("\n❌ 错误：没有找到 'account_data' 键！")

    except Exception as e:
        print(f"\n❌ 调用 prepare_dashboard_data 失败:")
        print(f"错误类型: {type(e).__name__}")
        print(f"错误信息: {str(e)}")
        traceback.print_exc()

def test_template_render():
    """测试模板渲染"""
    print("\n" + "="*80)
    print("测试模板渲染")
    print("="*80)

    try:
        from flask import Flask

        # 确保系统已初始化
        if not data_service or not trading_engine:
            print("系统未初始化，正在初始化...")
            initialize_system()

        # 创建Flask应用
        app = create_app()

        with app.app_context():
            from flask import render_template

            # 获取数据
            dashboard_data = prepare_dashboard_data(data_service, trading_engine)

            print(f"\n准备渲染模板，数据键: {list(dashboard_data.keys())}")

            # 尝试渲染 dashboard_modular.html
            print("\n尝试渲染 dashboard_modular.html...")
            result = render_template('dashboard_modular.html', **dashboard_data)
            print(f"✅ 渲染成功！返回内容长度: {len(result)} 字符")

    except Exception as e:
        print(f"\n❌ 模板渲染失败:")
        print(f"错误类型: {type(e).__name__}")
        print(f"错误信息: {str(e)}")
        traceback.print_exc()

if __name__ == '__main__':
    test_dashboard_data()
    test_template_render()
