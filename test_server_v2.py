import flask
import sys
import os

print(f"Python version: {sys.version}")
print(f"Working directory: {os.getcwd()}")

# 使用更简单的配置
app = flask.Flask(__name__)
app.config['DEBUG'] = False
app.config['TESTING'] = False

@app.route('/')
def hello():
    return "Hello from Flask v2!"

@app.route('/test')
def test():
    return {"status": "success", "message": "Flask is working!"}

if __name__ == '__main__':
    print("Starting Flask server on port 8902...")
    try:
        app.run(host='127.0.0.1', port=8902, debug=False, use_reloader=False)
    except Exception as e:
        print(f"Error starting server: {e}")
        import traceback
        traceback.print_exc()