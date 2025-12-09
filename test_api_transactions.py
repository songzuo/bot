#!/usr/bin/env python
# -*- coding: utf-8 -*-
import requests
import json

response = requests.get('http://127.0.0.1:8081/api/v1/account/transactions')
data = response.json()

print(f"API返回交易流水数量: {len(data)}")
print("\n前3条记录:")
for i in range(min(3, len(data))):
    item = data[i]
    print(f"  [{i+1}] {item.get('type_text', '')} - ${item.get('amount', 0):.2f} - {item.get('note', '')}")

print("\n最后3条记录:")
for i in range(max(0, len(data)-3), len(data)):
    item = data[i]
    print(f"  [{i+1}] {item.get('type_text', '')} - ${item.get('amount', 0):.2f} - {item.get('note', '')}")
