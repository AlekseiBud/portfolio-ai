"""Сервис отправки email — собирает письма и отправляет через SMTPHandler."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import List, Tuple

from ..config import Config
from ..handlers.smtp_handler import EmailMessageDTO, SMTPHandler
from ..validators.contact_validator import ContactData

logger = logging.getLogger(__name__)


@dataclass
class EmailSendResult:
    owner_ok: bool
    user_ok: bool
    owner_error: str = ""
    user_error: str = ""

    @property
    def any_ok(self) -> bool:
        return self.owner_ok or self.user_ok

    @property
    def all_ok(self) -> bool:
        return self.owner_ok and self.user_ok


class EmailService:
    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.handler = SMTPHandler(cfg)

    def _build_messages(self, data: ContactData, improved_comment: str) -> List[EmailMessageDTO]:
        owner_text = (
            f"Поступила новая заявка с сайта-портфолио.\n\n"
            f"Имя: {data.name}\n"
            f"Телефон: {data.phone}\n"
            f"Email: {data.email}\n\n"
            f"Комментарий клиента:\n{data.comment}\n\n"
            f"Комментарий после ИИ-коррекции:\n{improved_comment}"
        )
        user_text = (
            f"Здравствуйте, {data.name}!\n\n"
            f"Спасибо за обращение. Я свяжусь с вами в ближайшее время.\n\n"
            f"Ваш комментарий:\n«{data.comment}»\n\n"
            f"Вот отредактированная версия, которую я получил(а):\n"
            f"«{improved_comment}»"
        )

        return [
            EmailMessageDTO(
                subject=f"Новая заявка с сайта-портфолио от {data.name}",
                text=owner_text,
                to=self.cfg.owner_email,
                from_addr=self.cfg.from_email,
                from_name="Робот Сайта",
            ),
            EmailMessageDTO(
                subject="Ваше обращение принято",
                text=user_text,
                to=data.email,
                from_addr=self.cfg.from_email,
                from_name="Разработчик",
            ),
        ]

    def send(self, data: ContactData, improved_comment: str) -> EmailSendResult:
        messages = self._build_messages(data, improved_comment)
        try:
            results: List[Tuple[bool, str]] = self.handler.send(messages)
        except Exception as exc:  # noqa: BLE001
            logger.exception("SMTP: критическая ошибка отправки: %s", exc)
            return EmailSendResult(
                owner_ok=False,
                user_ok=False,
                owner_error=str(exc),
                user_error=str(exc),
            )

        owner_ok, owner_info = results[0] if results else (False, "no_message")
        user_ok, user_info = results[1] if len(results) > 1 else (False, "no_message")

        return EmailSendResult(
            owner_ok=owner_ok,
            user_ok=user_ok,
            owner_error="" if owner_ok else owner_info,
            user_error="" if user_ok else user_info,
        )
