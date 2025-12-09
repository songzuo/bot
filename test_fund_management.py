#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试资金管理功能
"""

import requests
import json

def test_fund_management():
    print('=== 测试资金管理功能 ===')
    print()

    # 先检查当前余额
    current_balance = 1000.0
    try:
        response = requests.get('http://127.0.0.1:9000/api/v1/account/balance', timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                current_balance = data['data']['account_balance']
                print(f'当前账户余额: ${current_balance:.2f}')
            else:
                print('获取余额失败')
        else:
            print(f'获取余额失败: {response.status_code}')
    except Exception as e:
        print(f'获取余额错误: {e}')

    print()
    print('=== 测试入金API ===')
    # 测试入金100
    try:
        response = requests.post('http://127.0.0.1:9000/api/v1/account/deposit',
                                json={'amount': 100, 'note': '测试入金100'},
                                timeout=5)
        print(f'Status Code: {response.status_code}')
        if response.status_code == 200:
            data = response.json()
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(f'Response: {response.text[:500]}')
    except Exception as e:
        print(f'Error: {e}')

    print()
    print('=== 测试出金API ===')
    # 测试出金50
    try:
        response = requests.post('http://127.0.0.1:9000/api/v1/account/withdraw',
                                json={'amount': 50, 'note': '测试出金50'},
                                timeout=5)
        print(f'Status Code: {response.status_code}')
        if response.status_code == 200:
            data = response.json()
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(f'Response: {response.text[:500]}')
    except Exception as e:
        print(f'Error: {e}')

    print()
    print('=== 测试余额变化 ===')
    # 再次检查余额
    try:
        response = requests.get('http://127.0.0.1:9000/api/v1/account/balance', timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                new_balance = data['data']['account_balance']
                print(f'当前账户余额: ${new_balance:.2f}')
                print(f'变化: ${new_balance - current_balance:.2f}')
                if new_balance == current_balance + 50:
                    print('[OK] Fund management is working!')
                else:
                    print('[ERROR] Balance change is abnormal')
            else:
                print('获取余额失败')
        else:
            print(f'获取余额失败: {response.status_code}')
    except Exception as e:
        print(f'获取余额错误: {e}')

    print()
    print('=== 测试错误情况 ===')
    # 测试负数入金
    try:
        response = requests.post('http://127.0.0.1:9000/api/v1/account/deposit',
                                json={'amount': -10, 'note': '测试负数入金'},
                                timeout=5)
        print(f'负数入金 - Status Code: {response.status_code}')
        if response.status_code == 200:
            data = response.json()
            if not data.get('success'):
                print('[OK] Correctly rejected negative deposit')
            else:
                print('[ERROR] Incorrectly accepted negative deposit')
    except Exception as e:
        print(f'Error: {e}')

    # 测试超额出金
    try:
        response = requests.post('http://127.0.0.1:9000/api/v1/account/withdraw',
                                json={'amount': 999999, 'note': '测试超额出金'},
                                timeout=5)
        print(f'超额出金 - Status Code: {response.status_code}')
        if response.status_code == 200:
            data = response.json()
            if not data.get('success'):
                print('[OK] Correctly rejected excessive withdrawal')
            else:
                print('[ERROR] Incorrectly accepted excessive withdrawal')
    except Exception as e:
        print(f'Error: {e}')

if __name__ == '__main__':
    test_fund_management()
