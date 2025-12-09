#!/usr/bin/env python
import requests
import json

response = requests.get('http://127.0.0.1:8081/api/v1/account/transactions')
data = response.json()

print(f'API返回交易流水数量: {data["data"]["count"]}')
if data['data']['count'] > 0:
    print('前3条记录:')
    for i, item in enumerate(data['data']['transactions'][:3]):
        print(f'  [{i+1}] {item.get("type_text", item.get("type", ""))} - ${item.get("amount", 0):.2f}')
else:
    print('返回空数组！')
