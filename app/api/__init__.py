"""Регистрация blueprints приложения."""
from flask import Flask


def register_blueprints(app: Flask) -> None:
    from .contact import contact_bp
    from .health import health_bp
    from .metrics import metrics_bp

    app.register_blueprint(contact_bp, url_prefix="/api")
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(metrics_bp, url_prefix="/api")
