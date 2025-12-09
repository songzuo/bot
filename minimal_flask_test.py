import flask
import sys

print(f"Python version: {sys.version}")
print(f"Flask version: {flask.__version__}")
print(f"Flask file: {flask.__file__}")

app = flask.Flask(__name__)

@app.route('/')
def hello():
    return "Hello from minimal Flask test!"

if __name__ == '__main__':
    print("Starting Flask server on port 8901...")
    app.run(host='127.0.0.1', port=8901, debug=False, use_reloader=False)