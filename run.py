"""Точка входа для запуска Flask-приложения."""
from __future__ import annotations

import os

from dotenv import load_dotenv

# Загружаем .env до создания приложения, чтобы Config получил значения
load_dotenv()

from app import create_app  # noqa: E402
from app.config import load_config  # noqa: E402

cfg = load_config()
app = create_app(cfg)


if __name__ == "__main__":
    app.run(
        host=cfg.host,
        port=cfg.port,
        debug=cfg.debug,
        use_reloader=False,
    )
