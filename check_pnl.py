import requests,json
r=requests.get('http://127.0.0.1:9000/api/v1/positions/prices',timeout=8)
data=r.json()
print('返回结构:',type(data))
if isinstance(data,list):
    for d in data:
        print(f"{d['symbol']}  price={d['current_price']}  pnl={d['unrealized_pnl']}")
else:
    print(data)