"""Health-check эндпоинт."""
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify

from ..config import Config

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health():
    cfg: Config = current_app.config["CONFIG_OBJ"]

    # Проверяем критичные зависимости
    smtp_configured = bool(cfg.smtp_user and cfg.smtp_password)
    ai_configured = bool(cfg.yc_api_key and cfg.yc_folder_id)

    overall_ok = smtp_configured and ai_configured

    return (
        jsonify(
            {
                "status": "ok" if overall_ok else "degraded",
                "service": cfg.service_name,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "checks": {
                    "smtp": smtp_configured,
                    "ai": ai_configured,
                },
            }
        ),
        200 if overall_ok else 503,
    )
