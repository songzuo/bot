import api_routes
import inspect

print('register_api_routes 存在:', hasattr(api_routes, 'register_api_routes'))

if hasattr(api_routes, 'register_api_routes'):
    lines = inspect.getsource(api_routes.register_api_routes).split('\n')
    print('\n前30行源码:')
    for i, line in enumerate(lines[:30]):
        print(f'{i+1}: {line}')

