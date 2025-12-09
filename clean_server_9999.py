from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/")
def index():
    return jsonify({"message": "This is the root of the clean server."})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8888, debug=False)
