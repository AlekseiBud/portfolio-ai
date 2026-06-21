"""Кастомные исключения и глобальные error handlers для Flask."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Базовый класс ошибок API с HTTP-статусом и машинным кодом."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "error": self.code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class BadRequestError(ApiError):
    status_code = 400
    code = "bad_request"


class ValidationError(ApiError):
    status_code = 422
    code = "validation_error"


class MethodNotAllowedError(ApiError):
    status_code = 405
    code = "method_not_allowed"


class RateLimitError(ApiError):
    status_code = 429
    code = "too_many_requests"


class NotFoundError(ApiError):
    status_code = 404
    code = "not_found"


class UpstreamError(ApiError):
    """Ошибка внешнего сервиса (SMTP, AI и т. п.)."""

    status_code = 502
    code = "upstream_error"


def _json_error(status: int, code: str, message: str, **extra: Any):
    payload: Dict[str, Any] = {"error": code, "message": message}
    if extra:
        payload["details"] = extra
    response = jsonify(payload)
    response.status_code = status
    return response


def register_error_handlers(app: Flask) -> None:
    """Регистрирует глобальные обработчики ошибок."""

    @app.errorhandler(ApiError)
    def handle_api_error(exc: ApiError):
        if exc.status_code >= 500:
            logger.exception("API error: %s", exc.message)
        else:
            logger.warning("API client error: %s — %s", exc.code, exc.message)
        return _json_error(exc.status_code, exc.code, exc.message, **exc.details)

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        # werkzeug HTTP-исключения (404, 405, ...)
        code = (exc.name or "http_error").lower().replace(" ", "_")
        return _json_error(exc.code or 500, code, exc.description or exc.name or "HTTP error")

    @app.errorhandler(Exception)
    def handle_unexpected(exc: Exception):
        logger.exception(
            "Unhandled exception on %s %s", request.method, request.path
        )
        return _json_error(
            500, "internal_error", "Внутренняя ошибка сервера"
        )
