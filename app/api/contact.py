"""POST /api/contact — основной эндпоинт формы обратной связи."""
import logging
import time

from flask import Blueprint, current_app, jsonify, request

from ..errors import BadRequestError, MethodNotAllowedError
from ..services.contact_service import ContactService
from ..utils.responses import json_response

logger = logging.getLogger(__name__)

contact_bp = Blueprint("contact", __name__)


def _client_ip() -> str:
    """Извлекает IP клиента, учитывая прокси-заголовки."""
    fwd = request.headers.get("X-Forwarded-For")
    if fwd:
        # Берём первый IP из цепочки
        return fwd.split(",")[0].strip()
    real = request.headers.get("X-Real-IP")
    if real:
        return real.strip()
    return request.remote_addr or "unknown"


@contact_bp.route("/contact", methods=["POST"])
def submit_contact():
    if request.method != "POST":
        raise MethodNotAllowedError("Допускается только метод POST")

    started = time.perf_counter()
    payload = request.get_json(silent=True)
    if payload is None:
        raise BadRequestError("Тело запроса должно быть валидным JSON")

    ip = _client_ip()
    user_agent = request.headers.get("User-Agent", "")[:512]
    cfg = current_app.config["CONFIG_OBJ"]

    service = ContactService(cfg=cfg)
    result = service.submit(payload=payload, ip=ip, user_agent=user_agent)

    duration_ms = int((time.perf_counter() - started) * 1000)
    logger.info(
        "POST /api/contact handled in %sms ip=%s status=%s",
        duration_ms,
        ip,
        result.get("status"),
    )

    return json_response(result["body"], result["http_status"])
