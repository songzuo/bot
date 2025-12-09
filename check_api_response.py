#!/usr/bin/env python
import requests
import json

response = requests.get('http://127.0.0.1:8081/api/v1/account/transactions')
print(f"Status Code: {response.status_code}")
print(f"Response Type: {type(response.text)}")
print(f"Response Content:\n{response.text[:500]}")
