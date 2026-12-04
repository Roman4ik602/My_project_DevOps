"""players-service: отвечает только за данные о футболистах."""
import os
import time

import psycopg
from flask import Flask, jsonify, request
from psycopg.rows import dict_row

DATABASE_URL = os.environ["DATABASE_URL"]
FIELDS = ("name", "country", "position", "style")

SEED = [
    ("Lionel Messi", "Аргентина", "нападающий", "техника, дриблинг, передачи"),
    ("Cristiano Ronaldo", "Португалия", "нападающий", "скорость, удар, игра в воздухе"),
    ("Kylian Mbappe", "Франция", "нападающий", "скорость, ускорение, завершение атак"),
    ("Erling Haaland", "Норвегия", "нападающий", "физическая мощь, скорость, завершение атак"),
]


def connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db(attempts=30):
    """Создаёт таблицу и начальные данные. Ждёт, пока база станет доступна."""
    for attempt in range(attempts):
        try:
            with connect() as conn:
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS players (
                           id SERIAL PRIMARY KEY,
                           name TEXT NOT NULL UNIQUE,
                           country TEXT NOT NULL,
                           position TEXT NOT NULL,
                           style TEXT NOT NULL)"""
                )
                for row in SEED:
                    conn.execute(
                        "INSERT INTO players (name, country, position, style) "
                        "VALUES (%s, %s, %s, %s) ON CONFLICT (name) DO NOTHING",
                        row,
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
    return jsonify(status="ok", service="players-service")


@app.get("/players")
def list_players():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM players ORDER BY id").fetchall()
    return jsonify(rows)


@app.get("/players/<int:player_id>")
def get_player(player_id):
    with connect() as conn:
        row = conn.execute("SELECT * FROM players WHERE id = %s", (player_id,)).fetchone()
    if row is None:
        return jsonify(error="игрок не найден"), 404
    return jsonify(row)


@app.post("/players")
def create_player():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not all(
        isinstance(data.get(f), str) and data[f].strip() for f in FIELDS
    ):
        return jsonify(error="нужны непустые поля: " + ", ".join(FIELDS)), 400
    with connect() as conn:
        row = conn.execute(
            "INSERT INTO players (name, country, position, style) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT (name) DO NOTHING RETURNING *",
            tuple(data[f].strip() for f in FIELDS),
        ).fetchone()
    if row is None:
        return jsonify(error="такой игрок уже есть"), 409
    return jsonify(row), 201


init_db()
