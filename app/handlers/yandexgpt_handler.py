"""Handler для YandexGPT через OpenAI-совместимый API."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from ..config import Config

logger = logging.getLogger(__name__)


@dataclass
class AIResult:
    text: str
    model: str
    used_fallback: bool


class YandexGPTHandler:
    """Клиент YandexGPT через OpenAI-совместимый эндпоинт."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def is_configured(self) -> bool:
        return bool(self.cfg.yc_api_key and self.cfg.yc_folder_id)

    def _model_uri(self) -> str:
        return f"gpt://{self.cfg.yc_folder_id}/{self.cfg.yandex_model}"

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.cfg.yc_api_key}",
            "OpenAI-Project": self.cfg.yc_folder_id,
            "Content-Type": "application/json",
        }

    def correct_text(
        self, text: str, *, instructions: Optional[str] = None
    ) -> AIResult:
        """Возвращает улучшенный (отредактированный) текст.

        При недоступности API поднимает исключение, чтобы сервис
        выше мог выполнить graceful fallback.
        """
        if not self.is_configured():
            raise RuntimeError("YandexGPT не настроен (YC_API_KEY / YC_FOLDER_ID)")

        system_prompt = (
            instructions
            or (
                "Ты профессиональный ИИ-редактор. Твоя задача — взять небрежный, "
                "разговорный или сырой текст пользователя и превратить его в "
                "вежливое, деловое, структурированное обращение к веб-разработчику. "
                "Исправь грамматические ошибки. Сохрани суть запроса. "
                "Верни ТОЛЬКО улучшенный текст, без лишних приветствий "
                "и комментариев от себя."
            )
        )

        url = f"{self.cfg.yandexgpt_base_url}/responses"
        payload = {
            "model": self._model_uri(),
            "input": text,
            "instructions": system_prompt,
            "temperature": 0.3,
            "max_output_tokens": 1000,
        }

        try:
            with httpx.Client(timeout=self.cfg.ai_timeout_seconds) as client:
                response = client.post(url, json=payload, headers=self._headers())
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            logger.exception("YandexGPT HTTP error: %s", exc)
            raise RuntimeError(f"YandexGPT недоступен: {exc}") from exc

        # OpenAI Responses API: основной текст лежит в output[].content[].text
        text_out = self._extract_text(data)
        if not text_out:
            logger.error("YandexGPT: пустой ответ: %s", data)
            raise RuntimeError("YandexGPT вернул пустой результат")

        return AIResult(text=text_out.strip(), model=self._model_uri(), used_fallback=False)

    @staticmethod
    def _extract_text(data: dict) -> str:
        # Совместимость с OpenAI Responses API и возможными альтернативами
        if "output_text" in data and isinstance(data["output_text"], str):
            return data["output_text"]

        for item in data.get("output", []):
            if not isinstance(item, dict):
                continue
            for content in item.get("content", []):
                if not isinstance(content, dict):
                    continue
                # text или output_text поле
                if content.get("type") in {"output_text", "text"} and "text" in content:
                    return content["text"]
        # Фолбэк: chat completions style
        choices = data.get("choices")
        if choices and isinstance(choices, list):
            first = choices[0]
            if isinstance(first, dict):
                msg = first.get("message") or {}
                content = msg.get("content")
                if isinstance(content, str):
                    return content
        return ""
