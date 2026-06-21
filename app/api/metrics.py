"""Эндпоинт метрик и OpenAPI/Swagger документация."""
import json
import os

from flask import Blueprint, Response, current_app, jsonify, send_from_directory

from ..config import Config
from ..repositories.metrics_repository import MetricsRepository
from ..repositories.rate_limit_repository import RateLimitRepository

metrics_bp = Blueprint("metrics", __name__)


@metrics_bp.route("/metrics", methods=["GET"])
def metrics():
    """Возвращает агрегированную статистику обращений."""
    cfg: Config = current_app.config["CONFIG_OBJ"]

    metrics_repo = MetricsRepository(
        metrics_dir=os.path.join(cfg.data_dir, "metrics")
    )
    rate_limit_repo = RateLimitRepository(
        storage_dir=os.path.join(cfg.data_dir, "rate_limit")
    )

    stats = metrics_repo.get_summary()
    stats["active_rate_limit_keys"] = rate_limit_repo.count_active_keys()

    return jsonify({"service": cfg.service_name, "metrics": stats}), 200


@metrics_bp.route("/openapi.json", methods=["GET"])
def openapi_json():
    cfg: Config = current_app.config["CONFIG_OBJ"]
    docs_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "docs"
    )
    spec_path = os.path.join(docs_dir, "openapi.json")
    if not os.path.exists(spec_path):
        return jsonify({"error": "not_found", "message": "openapi.json не найден"}), 404
    with open(spec_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Подставляем актуальный host из конфигурации (необязательно, но удобно)
    data.setdefault("servers", [])
    data["servers"].insert(0, {"url": f"http://{cfg.host}:{cfg.port}"})
    return jsonify(data)


@metrics_bp.route("/docs", methods=["GET"])
def swagger_ui():
    """Минимальный Swagger UI на CDN."""
    cfg: Config = current_app.config["CONFIG_OBJ"]
    html = f"""<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <title>{cfg.service_name} — API Docs</title>
  <link rel=\"stylesheet\" href=\"https://unpkg.com/swagger-ui-dist@5/swagger-ui.css\" />
</head>
<body>
  <div id=\"swagger-ui\"></div>
  <script src=\"https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js\"></script>
  <script>
    window.onload = () => {{
      window.ui = SwaggerUIBundle({{
        url: '/api/openapi.json',
        dom_id: '#swagger-ui',
        presets: [SwaggerUIBundle.presets.apis],
        layout: 'BaseLayout',
      }});
    }};
  </script>
</body>
</html>"""
    return Response(html, mimetype="text/html")
