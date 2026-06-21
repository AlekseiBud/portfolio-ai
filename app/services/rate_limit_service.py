"""Rate limit service — обёртка над репозиторием rate-limit."""
from __future__ import annotations

import logging
import os
from typing import Dict

from ..config import Config
from ..repositories.rate_limit_repository import RateLimitRepository

logger = logging.getLogger(__name__)


class RateLimitService:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.repo = RateLimitRepository(
            storage_dir=os.path.join(cfg.data_dir, "rate_limit")
        )

    def check(self, ip: str) -> Dict[str, int]:
        return self.repo.hit(
            ip,
            limit=self.cfg.rate_limit_requests,
            window_seconds=self.cfg.rate_limit_window_seconds,
        )
