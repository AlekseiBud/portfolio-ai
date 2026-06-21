"""Flask application factory.

Используется паттерн Application Factory для удобства тестирования
и изоляции конфигурации.
"""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from typing import Optional

from flask import Flask, jsonify
from flask_cors import CORS

from .config import Config, load_config
from .errors import register_error_handlers


def _configure_logging(app: Flask, log_file_path: str) -> None:
    """Настраивает логирование в файл и в консоль."""
    log_level = logging.DEBUG if app.config["DEBUG"] else logging.INFO
    root = logging.getLogger()
    root.setLevel(log_level)

    # Удаляем дефолтные хэндлеры Flask, чтобы избежать дублирования
    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    file_handler = RotatingFileHandler(
        log_file_path, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    logging.getLogger("werkzeug").setLevel(logging.WARNING)


def _ensure_data_dirs(app: Flask) -> None:
    """Создаёт каталоги для логов, метрик и rate-limit данных."""
    base = app.config["DATA_DIR"]
    paths = [
        base,
        os.path.join(base, "logs"),
        os.path.join(base, "metrics"),
        os.path.join(base, "rate_limit"),
    ]
    for path in paths:
        os.makedirs(path, exist_ok=True)


def create_app(config: Optional[Config] = None) -> Flask:
    """Фабрика Flask-приложения."""
    app = Flask(__name__)

    cfg = config or load_config()

    # Кладём конфигурацию в app.config, чтобы доставать из любого места.
    # Dataclass-поля в нижнем регистре, поэтому from_object не подхватит их —
    # прокидываем явно по имени поля.
    for f in cfg.__dataclass_fields__:  # type: ignore[attr-defined]
        app.config[f.upper()] = getattr(cfg, f)
    app.config["CONFIG_OBJ"] = cfg

    os.makedirs(cfg.data_dir, exist_ok=True)
    _ensure_data_dirs(app)

    log_file = os.path.join(cfg.data_dir, "logs", "app.log")
    _configure_logging(app, log_file)

    # CORS
    CORS(
        app,
        resources={r"/api/*": {"origins": cfg.allowed_origins}},
        supports_credentials=False,
        expose_headers=["Content-Type"],
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "OPTIONS"],
    )

    register_error_handlers(app)

    # Регистрация blueprints
    from .api import register_blueprints

    register_blueprints(app)

    @app.route("/", methods=["GET"])
    def index():
        return jsonify(
            {
                "service": cfg.service_name,
                "status": "ok",
                "docs": "/api/docs",
                "openapi": "/api/openapi.json",
                "endpoints": {
                    "contact": "POST /api/contact",
                    "health": "GET /api/health",
                    "metrics": "GET /api/metrics",
                },
            }
        )

    return app
