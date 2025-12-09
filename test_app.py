from flask import Flask, jsonify

app = Flask(__name__)

@app.route('/')
def hello():
    return jsonify(message='Hello from the test app!')

if __name__ == '__main__':
    app.run(port=5001)