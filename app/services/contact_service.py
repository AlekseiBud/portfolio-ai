"""Главный сервис — координирует шаги обработки POST /api/contact."""
from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict, Optional

from ..config import Config
from ..errors import (
    BadRequestError,
    RateLimitError,
    UpstreamError,
    ValidationError,
)
from ..repositories.metrics_repository import MetricsRepository
from ..services.ai_service import AIService
from ..services.email_service import EmailService
from ..services.logger_service import LoggerService
from ..services.rate_limit_service import RateLimitService
from ..validators.contact_validator import validate_contact_payload

logger = logging.getLogger(__name__)


class ContactService:
    """Оркестратор: валидация → rate-limit → AI → email → ответ."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.rate_limiter = RateLimitService(cfg)
        self.ai = AIService(cfg)
        self.email = EmailService(cfg)
        self.logger = LoggerService(cfg)
        self.metrics = MetricsRepository(
            metrics_dir=os.path.join(cfg.data_dir, "metrics")
        )

    def submit(
        self, *, payload: Any, ip: str, user_agent: str = ""
    ) -> Dict[str, Any]:
        started = time.perf_counter()

        # 1. Rate limit
        rl = self.rate_limiter.check(ip)
        if not rl.get("allowed"):
            self.metrics.increment(rate_limited=1)
            self._log(
                endpoint="/api/contact",
                method="POST",
                ip=ip,
                status=429,
                duration_ms=self._ms_since(started),
                extra={"retry_after": rl.get("retry_after"), "user_agent": user_agent},
                message="Rate limit exceeded",
                level="warning",
            )
            raise RateLimitError(
                "Превышен лимит запросов. Попробуйте позже.",
                details={"retry_after_seconds": rl.get("retry_after", 0)},
            )

        # 2. Валидация
        try:
            data = validate_contact_payload(payload)
        except ValidationError as exc:
            self.metrics.increment(validation_errors=1)
            self._log(
                endpoint="/api/contact",
                method="POST",
                ip=ip,
                status=exc.status_code,
                duration_ms=self._ms_since(started),
                extra={"errors": exc.details.get("errors"), "user_agent": user_agent},
                message=exc.message,
                level="warning",
            )
            raise

        # 3. AI-улучшение текста (с graceful fallback внутри AIService)
        ai_result = self.ai.improve(data.comment)
        if ai_result.used_fallback:
            self.metrics.increment(ai_fallback=1)
        improved_comment = ai_result.text

        # 4. Отправка email
        send_result = self.email.send(data, improved_comment)
        if not send_result.all_ok:
            # Логируем причины
            if not send_result.owner_ok:
                logger.error("Owner email failed: %s", send_result.owner_error)
            if not send_result.user_ok:
                logger.error("User email failed: %s", send_result.user_error)

        # 5. Метрики и логи
        duration_ms = self._ms_since(started)

        if send_result.all_ok:
            self.metrics.increment(success=1)
            self._log(
                endpoint="/api/contact",
                method="POST",
                ip=ip,
                status=200,
                duration_ms=duration_ms,
                extra={
                    "email": data.email,
                    "phone": data.phone,
                    "ai_model": ai_result.model,
                    "ai_fallback": ai_result.used_fallback,
                    "user_agent": user_agent,
                },
                message="Contact form submitted",
                level="info",
            )
            return {
                "http_status": 200,
                "status": "ok",
                "body": {
                    "success": True,
                    "message": "Заявка успешно отправлена!",
                    "ai_used": not ai_result.used_fallback,
                },
            }

        # Частичный или полный провал email
        if not send_result.any_ok:
            self.metrics.increment(upstream_errors=1)
            self._log(
                endpoint="/api/contact",
                method="POST",
                ip=ip,
                status=502,
                duration_ms=duration_ms,
                extra={"owner_error": send_result.owner_error, "user_agent": user_agent},
                message="SMTP: оба письма не отправлены",
                level="error",
            )
            raise UpstreamError(
                "Не удалось отправить уведомления. Попробуйте позже.",
                details={"owner_error": send_result.owner_error},
            )

        # Владельцу ушло, пользователю — нет
        self.metrics.increment(upstream_errors=1)
        self._log(
            endpoint="/api/contact",
            method="POST",
            ip=ip,
            status=502,
            duration_ms=duration_ms,
            extra={"user_error": send_result.user_error, "user_agent": user_agent},
            message="SMTP: пользователю не ушло письмо",
            level="error",
        )
        return {
            "http_status": 502,
            "status": "partial",
            "body": {
                "success": False,
                "message": "Заявка получена, но копия письма вам не доставлена.",
                "owner_notified": True,
                "user_notified": False,
            },
        }

    @staticmethod
    def _ms_since(start: float) -> int:
        return int((time.perf_counter() - start) * 1000)

    def _log(
        self,
        *,
        endpoint: str,
        method: str,
        ip: str,
        status: int,
        duration_ms: int,
        extra: Optional[Dict[str, Any]] = None,
        message: str = "",
        level: str = "info",
    ) -> None:
        self.logger.record_request(
            endpoint=endpoint,
            method=method,
            ip=ip,
            status=status,
            duration_ms=duration_ms,
            extra=extra,
            message=message,
            level=level,
        )
