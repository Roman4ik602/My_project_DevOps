# Football Players

## О проекте

Football Players — учебное REST API-приложение об известных футболистах. Оно хранит имена игроков, страны, позиции и игровые стили, а также позволяет ставить игрокам оценки.

## Минимальный пользовательский сценарий

1. Пользователь получает список футболистов.
2. Выбирает игрока и ставит ему оценку от 1 до 10 с комментарием.
3. Открывает профиль игрока: данные, все оценки и средний балл.

## Сервисы

| Сервис | Ответственность | Хранение | Доступ |
|---|---|---|---|
| `gateway` | Единая точка входа, сборка профиля | нет | `localhost:8080` |
| `players-service` | Футболисты | таблица `players` | внутри сети Docker |
| `ratings-service` | Оценки | таблица `ratings` | внутри сети Docker |
| `db` | PostgreSQL 16 | volume `db_data` | внутри сети Docker |

Сервисы обращаются друг к другу по HTTP по именам из `docker-compose.yml`. `ratings-service` перед сохранением оценки проверяет в `players-service`, что игрок существует. База одна, но каждый сервис работает только со своей таблицей.

## Сайт

После запуска откройте http://localhost:8080: список футболистов, профиль с оценками, формы оценки и добавления игрока.

## API (через gateway)

| Метод и путь | Что делает |
|---|---|
| `GET /health` | Проверка gateway |
| `GET /players` | Список футболистов |
| `GET /players/{id}` | Один футболист |
| `POST /players` | Добавить: `name`, `country`, `position`, `style` |
| `POST /ratings` | Оценить: `player_id`, `score` (1–10), `comment` |
| `GET /players/{id}/profile` | Игрок вместе с оценками |

## Запуск

Нужен Docker с Docker Compose.

```bash
docker compose up --build -d --wait
docker compose ps
```

Остановка: `docker compose down` (данные сохраняются). Полный сброс вместе с базой: `docker compose down -v`.

## Проверка через curl

В Windows PowerShell эти команды лучше выполнять в Git Bash.

```bash
curl http://localhost:8080/health
curl http://localhost:8080/players
curl -X POST http://localhost:8080/ratings \
  -H "Content-Type: application/json" \
  -d '{"player_id": 1, "score": 10, "comment": "great dribbling"}'
curl http://localhost:8080/players/1/profile
curl -X POST http://localhost:8080/players \
  -H "Content-Type: application/json" \
  -d '{"name": "Luka Modric", "country": "Croatia", "position": "midfielder", "style": "passing"}'
```

Проверка ошибки (игрока нет, ожидается 404):

```bash
curl -i -X POST http://localhost:8080/ratings \
  -H "Content-Type: application/json" \
  -d '{"player_id": 999, "score": 5}'
```

## Проверка сохранения данных

```bash
docker compose down
docker compose up -d --wait
curl http://localhost:8080/players/1/profile   # оценка осталась
docker volume ls                               # есть volume ..._db_data
```

## Проверка с нуля (внимание: удаляет данные)

```bash
docker compose down -v
docker compose build --no-cache
docker compose up -d --wait
```

## Что показать на защите

- `docker compose ps` — все 4 контейнера в состоянии healthy;
- вывод команд curl из раздела проверки;
- профиль игрока до и после перезапуска;
- `docker compose logs --tail=20`;
- схемы C4.

## Архитектура Football Players (модель C4)

### Уровень 1. Context

```mermaid
flowchart TB
    user["Пользователь<br/>[Person]<br/>Смотрит и оценивает футболистов"]
    system["Football Players<br/>[Software System]<br/>REST API об известных футболистах"]
    user -->|"HTTP/JSON"| system
```

### Уровень 2. Container

```mermaid
flowchart TB
    user["Пользователь<br/>[Person]"]
    subgraph system["Football Players"]
        gateway["gateway<br/>[Container: Python, Flask]<br/>Единая точка входа"]
        players["players-service<br/>[Container: Python, Flask]<br/>Данные о футболистах"]
        ratings["ratings-service<br/>[Container: Python, Flask]<br/>Оценки футболистов"]
        db[("db<br/>[Container: PostgreSQL 16]<br/>volume db_data")]
    end
    user -->|"HTTP, порт 8080"| gateway
    gateway -->|"HTTP/JSON"| players
    gateway -->|"HTTP/JSON"| ratings
    ratings -->|"проверяет игрока, HTTP"| players
    players -->|"SQL: таблица players"| db
    ratings -->|"SQL: таблица ratings"| db
```

### Уровень 3. Component (ratings-service)

```mermaid
flowchart TB
    gateway["gateway<br/>[Container]"]
    subgraph ratings["ratings-service"]
        api["API оценок<br/>[Component: маршруты Flask]<br/>get_ratings, create_rating"]
        check["Проверка данных и игрока<br/>[Component: часть create_rating]"]
        repo["Доступ к данным<br/>[Component: connect, SQL]"]
        init["Инициализация БД<br/>[Component: init_db]"]
    end
    players["players-service<br/>[Container]"]
    db[("PostgreSQL<br/>[Container]")]
    gateway -->|"HTTP/JSON"| api
    api -->|"новая оценка"| check
    check -->|"GET /players/id"| players
    api -->|"чтение и запись"| repo
    repo -->|"SQL"| db
    init -->|"CREATE TABLE"| db
```
