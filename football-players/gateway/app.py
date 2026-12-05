"""gateway: единая точка входа. Своей базы нет, только обращается к сервисам."""
import os

import requests
from flask import Flask, Response, jsonify, request

PLAYERS_URL = os.environ.get("PLAYERS_URL", "http://players-service:8000")
RATINGS_URL = os.environ.get("RATINGS_URL", "http://ratings-service:8000")

app = Flask(__name__)
app.json.ensure_ascii = False


@app.errorhandler(requests.RequestException)
def service_unavailable(_error):
    return jsonify(error="внутренний сервис недоступен"), 503


def forward(url):
    """Передаёт запрос во внутренний сервис и возвращает его ответ."""
    reply = requests.request(
        request.method,
        url,
        data=request.get_data(),
        headers={"Content-Type": request.content_type or "application/json"},
        timeout=5,
    )
    return Response(reply.content, reply.status_code,
                    content_type=reply.headers.get("Content-Type"))


@app.get("/")
def index():
    """Главная страница сайта."""
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    return jsonify(status="ok", service="gateway")


@app.route("/players", methods=["GET", "POST"])
def players():
    return forward(f"{PLAYERS_URL}/players")


@app.get("/players/<int:player_id>")
def player(player_id):
    return forward(f"{PLAYERS_URL}/players/{player_id}")


@app.post("/ratings")
def ratings():
    return forward(f"{RATINGS_URL}/ratings")


@app.get("/players/<int:player_id>/profile")
def profile(player_id):
    """Собирает данные игрока и его оценки из двух сервисов."""
    player_reply = requests.get(f"{PLAYERS_URL}/players/{player_id}", timeout=5)
    if player_reply.status_code == 404:
        return jsonify(error="игрок не найден"), 404
    ratings_reply = requests.get(f"{RATINGS_URL}/ratings/{player_id}", timeout=5)
    if not (player_reply.ok and ratings_reply.ok):
        return jsonify(error="ошибка внутреннего сервиса"), 502
    return jsonify(player=player_reply.json(), rating=ratings_reply.json())
