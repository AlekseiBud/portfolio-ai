"""Сервис для улучшения текста через YandexGPT с graceful fallback."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from ..config import Config
from ..handlers.yandexgpt_handler import YandexGPTHandler

logger = logging.getLogger(__name__)


@dataclass
class AIServiceResult:
    text: str
    used_fallback: bool
    model: str


class AIService:
    """Высокоуровневая обёртка над YandexGPT с graceful fallback."""

    FALLBACK_NOTICE = (
        "\n\n— примечание: ИИ-корректор временно недоступен, текст отправлен "
        "без автоматического улучшения."
    )

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.handler = YandexGPTHandler(cfg)

    def improve(self, text: str) -> AIServiceResult:
        """Возвращает улучшенный текст; при ошибке — исходный + пометка."""
        if not self.handler.is_configured():
            logger.warning("AI: клиент не настроен, пропускаем улучшение")
            return AIServiceResult(
                text=text + self.FALLBACK_NOTICE,
                used_fallback=True,
                model="disabled",
            )

        try:
            result = self.handler.correct_text(text)
            logger.info("AI: текст успешно улучшен моделью %s", result.model)
            return AIServiceResult(
                text=result.text, used_fallback=False, model=result.model
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("AI: fallback на исходный текст: %s", exc)
            return AIServiceResult(
                text=text + self.FALLBACK_NOTICE,
                used_fallback=True,
                model="fallback",
            )
