from flask import Flask

app = Flask(__name__)


@app.get("/")
def index():
    return "COMM034 text analysis service is running."