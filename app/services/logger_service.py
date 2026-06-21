"""Логгер запросов — сохраняет структурированные события в файл."""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

from ..config import Config
from ..repositories.log_repository import LogRepository

logger = logging.getLogger(__name__)


class LoggerService:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.repo = LogRepository(log_dir=os.path.join(cfg.data_dir, "logs"))

    def record_request(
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
        try:
            self.repo.write(
                endpoint=endpoint,
                method=method,
                ip=ip,
                status=status,
                duration_ms=duration_ms,
                level=level,
                extra=extra,
                message=message,
            )
        except Exception as exc:  # noqa: BLE001
            # Логирование не должно ломать запрос
            logger.exception("Не удалось записать лог: %s", exc)
