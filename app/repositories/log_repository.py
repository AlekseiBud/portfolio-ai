"""Репозиторий логирования запросов в файл."""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class LogRepository:
    """Потокобезопасная запись JSON-логов в файл."""

    def __init__(self, log_dir: str, filename: str = "requests.log") -> None:
        self.log_dir = log_dir
        self.file_path = os.path.join(log_dir, filename)
        os.makedirs(log_dir, exist_ok=True)
        self._lock = threading.Lock()

    def write(
        self,
        *,
        endpoint: str,
        method: str,
        ip: str,
        status: int,
        duration_ms: int,
        level: str = "info",
        extra: Optional[Dict[str, Any]] = None,
        message: str = "",
    ) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "endpoint": endpoint,
            "method": method,
            "ip": ip,
            "status": status,
            "duration_ms": duration_ms,
            "message": message,
        }
        if extra:
            # Не логируем чувствительные поля
            safe_extra = {
                k: ("***REDACTED***" if k.lower() in {"password", "token", "api_key"} else v)
                for k, v in extra.items()
            }
            record["extra"] = safe_extra

        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")

        if level == "error":
            logger.error("%s %s — %s", method, endpoint, message)
        else:
            logger.info("%s %s — %s", method, endpoint, message)
