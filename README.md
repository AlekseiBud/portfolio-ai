# Portfolio AI Backend

Backend-сервис лендинг-презентации разработчика с AI-улучшением текста и email-уведомлениями.

## Стек

| Слой        | Технология                                    |
|-------------|-----------------------------------------------|
| Язык        | Python 3.10+                                  |
| Веб-фреймворк | Flask 3                                      |
| AI          | YandexGPT через OpenAI-совместимый эндпоинт  |
| HTTP-клиент | `httpx`                                       |
| Email       | `smtplib` (встроенный)                        |
| CORS        | `flask-cors`                                  |
| Конфиг      | `.env` через `python-dotenv`                  |
| Хранилище   | Файловая система (JSON)                       |

## Возможности

- `POST /api/contact` — форма обратной связи: валидация → rate-limit → AI-улучшение текста → отправка email (владельцу + копия клиенту).
- `GET  /api/health` — статус сервиса и проверка критичных зависимостей.
- `GET  /api/metrics` — агрегированная статистика обращений (за день и за всё время).
- `GET  /api/docs` — Swagger UI.
- `GET  /api/openapi.json` — OpenAPI 3.0 спецификация.
- `GET  /` — индексная страница со ссылками на эндпоинты.
- Rate limiting (sliding window) по IP — настраивается через `RATE_LIMIT_REQUESTS` и `RATE_LIMIT_WINDOW_SECONDS`.
- Graceful fallback: если YandexGPT недоступен, заявка всё равно отправляется с пометкой.
- Логирование всех запросов в JSON-файл (`data/logs/requests.log`, ротация).
- Глобальный error handler с единым форматом ошибок.

## Структура проекта

```
portfolio-ai/
├── app/
│   ├── __init__.py              # Flask app factory
│   ├── config.py                # Конфигурация из env (dataclass)
│   ├── errors.py                # Кастомные исключения + error handlers
│   │
│   ├── api/                     # === CONTROLLERS (Blueprints) ===
│   │   ├── __init__.py
│   │   ├── contact.py           # POST /api/contact
│   │   ├── health.py            # GET  /api/health
│   │   └── metrics.py           # GET  /api/metrics + OpenAPI/Swagger
│   │
│   ├── services/                # === SERVICES (бизнес-логика) ===
│   │   ├── contact_service.py   # Оркестратор: validate → rate-limit → AI → email
│   │   ├── email_service.py     # Формирование и отправка писем
│   │   ├── ai_service.py        # YandexGPT + graceful fallback
│   │   ├── rate_limit_service.py
│   │   └── logger_service.py
│   │
│   ├── repositories/            # === REPOSITORIES (работа с файлами) ===
│   │   ├── log_repository.py        # JSON-логи в data/logs
│   │   ├── metrics_repository.py    # Счётчики по дням в data/metrics
│   │   └── rate_limit_repository.py # Sliding window в data/rate_limit
│   │
│   ├── handlers/                # === HANDLERS (внешние интеграции) ===
│   │   ├── smtp_handler.py          # SMTP-клиент
│   │   └── yandexgpt_handler.py     # YandexGPT через OpenAI-совместимый API
│   │
│   ├── validators/              # Валидаторы входящих данных
│   │   └── contact_validator.py
│   │
│   └── utils/
│       └── responses.py
│
├── data/                        # Создаётся автоматически при старте
│   ├── logs/
│   ├── metrics/
│   └── rate_limit/
│
├── docs/
│   ├── openapi.json             # OpenAPI 3.0
│   └── postman_collection.json  # Postman-коллекция
│
├── .env.example
├── .gitignore
├── requirements.txt
├── run.py                       # Точка входа
└── README.md
```

Архитектура — слоистая, согласно ТЗ:

```
Controller (Blueprint)  →  Service (бизнес-логика)  →  Repository / Handler (I/O)
```

## Запуск

### 1. Установить зависимости

Требуется **Python 3.10+**.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Настроить переменные окружения

```bash
cp .env.example .env
# Отредактируйте .env, заполните SMTP_* и YC_*
```

Минимально необходимо:

- `SMTP_USER`, `SMTP_PASSWORD`, `FROM_EMAIL`, `OWNER_EMAIL` — для отправки писем.
- `YC_API_KEY`, `YC_FOLDER_ID` — для AI-улучшения текста (опционально: без них сервис работает, но AI выключен).

### 3. Запустить

```bash
python run.py
# или
flask --app run.py run --host 0.0.0.0 --port 5000
```

После старта будут доступны:

- `http://localhost:5000/` — индекс
- `http://localhost:5000/api/docs` — Swagger UI
- `http://localhost:5000/api/health` — health-check
- `http://localhost:5000/api/metrics` — метрики

## API

### `POST /api/contact`

**Запрос:**

```bash
curl -X POST http://localhost:5000/api/contact \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Иван Петров",
    "phone": "+7 (999) 123-45-67",
    "email": "ivan@example.com",
    "comment": "Здравствуйте, нужен лендинг для кофейни. Бюджет ~150к."
  }'
```

**Успешный ответ (200):**

```json
{
  "success": true,
  "message": "Заявка успешно отправлена!",
  "ai_used": true
}
```

**Ошибки валидации (422):**

```json
{
  "error": "validation_error",
  "message": "Ошибки валидации полей формы",
  "details": {
    "errors": [
      { "field": "email", "message": "Некорректный формат email" }
    ]
  }
}
```

**Превышен rate-limit (429):**

```json
{
  "error": "too_many_requests",
  "message": "Превышен лимит запросов. Попробуйте позже.",
  "details": { "retry_after_seconds": 42 }
}
```

**Ошибка SMTP (502):**

```json
{
  "error": "upstream_error",
  "message": "Не удалось отправить уведомления. Попробуйте позже.",
  "details": { "owner_error": "SMTP AUTH failed" }
}
```

### `GET /api/health`

```bash
curl http://localhost:5000/api/health
```

```json
{
  "status": "ok",
  "service": "portfolio-ai-backend",
  "timestamp": "2026-06-21T12:34:56+00:00",
  "checks": { "smtp": true, "ai": true }
}
```

Если какая-то зависимость не настроена — статус `degraded` и HTTP 503.

### `GET /api/metrics`

```bash
curl http://localhost:5000/api/metrics
```

```json
{
  "service": "portfolio-ai-backend",
  "metrics": {
    "today": {
      "date": "2026-06-21",
      "total": 12,
      "success": 10,
      "validation_errors": 1,
      "rate_limited": 0,
      "upstream_errors": 1,
      "server_errors": 0,
      "ai_fallback": 0
    },
    "all_time": { ... },
    "days_tracked": 7,
    "active_rate_limit_keys": 4
  }
}
```

## Деплой

### Render / Railway / VPS (gunicorn)

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:$PORT "run:app"
```

### Docker (опционально)

Создайте `Dockerfile`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "run:app"]
```

### ngrok для локального демо

```bash
ngrok http 5000
# Используйте выданный URL как baseUrl в Postman
```

## Переменные окружения

| Переменная                  | Назначение                                       | По умолчанию                |
|----------------------------|--------------------------------------------------|-----------------------------|
| `HOST`                     | Хост Flask-сервера                               | `0.0.0.0`                   |
| `PORT`                     | Порт                                             | `5000`                      |
| `DEBUG`                    | Режим отладки                                     | `false`                     |
| `ALLOWED_ORIGINS`          | CORS: `*` или CSV                                 | `*`                         |
| `RATE_LIMIT_REQUESTS`      | Запросов на окно                                  | `6`                         |
| `RATE_LIMIT_WINDOW_SECONDS`| Окно rate-limit (сек)                            | `60`                        |
| `SMTP_HOST`                | SMTP-хост                                         | `smtp.yandex.ru`            |
| `SMTP_PORT`                | SMTP-порт                                         | `465`                       |
| `SMTP_SECURE`              | SSL/TLS                                           | `true`                      |
| `SMTP_USER`                | Логин SMTP                                        | —                           |
| `SMTP_PASSWORD`            | Пароль SMTP                                       | —                           |
| `FROM_EMAIL`               | Адрес отправителя                                 | —                           |
| `OWNER_EMAIL`              | Куда слать уведомления владельцу                  | —                           |
| `YC_API_KEY`               | API-ключ Yandex Cloud                             | —                           |
| `YC_FOLDER_ID`             | ID каталога Yandex Cloud                          | —                           |
| `YANDEX_MODEL`             | Имя модели                                        | `yandexgpt/latest`          |
| `YANDEXGPT_BASE_URL`       | Базовый URL OpenAI-совместимого API               | `https://ai.api.cloud.yandex.net/v1` |
| `AI_TIMEOUT_SECONDS`       | Таймаут AI-запроса                                | `15`                        |
| `DATA_DIR`                 | Каталог для логов/метрик/rate-limit              | `data`                      |
| `SERVICE_NAME`             | Имя сервиса в ответах                             | `portfolio-ai-backend`      |

## Хранение данных

| Данные         | Расположение                                   | Формат        |
|----------------|------------------------------------------------|---------------|
| Логи запросов  | `data/logs/requests.log` (ротация, 2 МБ × 5) | JSON Lines    |
| Метрики        | `data/metrics/YYYY-MM-DD.json`                  | JSON          |
| Rate limit     | `data/rate_limit/<ip>.json`                     | JSON          |

## AI-интеграция

- **Провайдер:** YandexGPT через OpenAI-совместимый эндпоинт (`/v1/responses`).
- **Fallback:** если API недоступен / вернул ошибку / не настроен — `AIService` подставляет исходный текст и добавляет пометку для владельца. Метрика `ai_fallback` инкрементируется, сервис продолжает работать.
- **Промпт (system instructions):**

  > Ты профессиональный ИИ-редактор. Твоя задача — взять небрежный, разговорный или сырой текст пользователя и превратить его в вежливое, деловое, структурированное обращение к веб-разработчику. Исправь грамматические ошибки. Сохрани суть запроса. Верни ТОЛЬКО улучшенный текст, без лишних приветствий и комментариев от себя.

- Параметры: `temperature=0.3`, `max_output_tokens=1000`, таймаут 15 сек.

## Что сделано с помощью AI

При разработке использовался AI-ассистент для:

- Генерации черновой структуры слоистой архитектуры и OpenAPI-спецификации.
- Подбора регулярных выражений для валидации email/телефона.
- Шаблонов Dockerfile и gunicorn-команд для деплоя.

Ручная доработка потребовалась для:

- Логики `sliding window` rate-limit и формата хранения (timestamp-массив вместо single counter, чтобы корректно работало скользящее окно).
- Промпта для YandexGPT (для качественных ответов на русском).
- Graceful fallback в `AIService` — нужно было аккуратно пробросить ошибку из `YandexGPTHandler`, не сломав основной поток.
- Тонкая настройка CORS и порядка CORS-headers (preflight).

## Лицензия

ISC
