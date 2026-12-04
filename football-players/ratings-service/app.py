"""ratings-service: отвечает только за оценки футболистов."""
import os
import time

import psycopg
import requests
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

DATABASE_URL = os.environ["DATABASE_URL"]
PLAYERS_URL = os.environ.get("PLAYERS_URL", "http://players-service:8000")


def connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db(attempts=30):
    for attempt in range(attempts):
        try:
            with connect() as conn:
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS ratings (
                           id SERIAL PRIMARY KEY,
                           player_id INTEGER NOT NULL,
                           score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 10),
                           comment TEXT NOT NULL DEFAULT '')"""
                )
            return
        except psycopg.OperationalError:
            if attempt == attempts - 1:
                raise
            time.sleep(1)


app = Flask(__name__)
app.json.ensure_ascii = False


@app.get("/health")
def health():
    return jsonify(status="ok", service="ratings-service")


@app.get("/ratings/<int:player_id>")
def get_ratings(player_id):
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, score, comment FROM ratings WHERE player_id = %s ORDER BY id",
            (player_id,),
        ).fetchall()
    average = round(sum(r["score"] for r in rows) / len(rows), 2) if rows else None
    return jsonify(player_id=player_id, count=len(rows), average=average, ratings=rows)


@app.post("/ratings")
def create_rating():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="нужен JSON-объект"), 400
    player_id, score = data.get("player_id"), data.get("score")
    comment = data.get("comment", "")
    # type() вместо isinstance(): true/false не должны считаться числами
    if type(player_id) is not int or not 1 <= player_id <= 2147483647:
        return jsonify(error="player_id должен быть положительным целым числом"), 400
    if type(score) is not int or not 1 <= score <= 10:
        return jsonify(error="score должен быть целым числом от 1 до 10"), 400
    if not isinstance(comment, str):
        return jsonify(error="comment должен быть строкой"), 400

    # Взаимодействие сервисов: проверяем, что игрок существует
    try:
        reply = requests.get(f"{PLAYERS_URL}/players/{player_id}", timeout=3)
    except requests.RequestException:
        return jsonify(error="players-service недоступен"), 503
    if reply.status_code == 404:
        return jsonify(error="игрок не найден"), 404
    if not reply.ok:
        return jsonify(error="ошибка players-service"), 502

    with connect() as conn:
        row = conn.execute(
            "INSERT INTO ratings (player_id, score, comment) VALUES (%s, %s, %s) RETURNING *",
            (player_id, score, comment),
        ).fetchone()
    return jsonify(row), 201


init_db()
