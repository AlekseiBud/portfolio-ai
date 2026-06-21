"""Handler для отправки email через SMTP."""
from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import List, Tuple

from ..config import Config

logger = logging.getLogger(__name__)


@dataclass
class EmailMessageDTO:
    subject: str
    text: str
    to: str
    from_addr: str
    from_name: str = ""


class SMTPHandler:
    """Инкапсулирует SMTP-соединение и отправку писем."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def _build_message(self, msg: EmailMessageDTO) -> EmailMessage:
        m = EmailMessage()
        m["Subject"] = msg.subject
        m["From"] = f'"{msg.from_name}" <{msg.from_addr}>' if msg.from_name else msg.from_addr
        m["To"] = msg.to
        m.set_content(msg.text, subtype="plain", charset="utf-8")
        return m

    def send(self, messages: List[EmailMessageDTO]) -> List[Tuple[bool, str]]:
        """Отправляет список писем. Возвращает список кортежей (ok, info)."""
        if not messages:
            return []

        if not (self.cfg.smtp_user and self.cfg.smtp_password):
            raise RuntimeError("SMTP не настроен: SMTP_USER/SMTP_PASSWORD не заданы")

        results: List[Tuple[bool, str]] = []
        try:
            logger.info(
                "Connecting to SMTP %s:%s as %s",
                self.cfg.smtp_host,
                self.cfg.smtp_port,
                self.cfg.smtp_user,
            )
            with smtplib.SMTP_SSL(
                self.cfg.smtp_host, self.cfg.smtp_port, timeout=10
            ) if self.cfg.smtp_secure else smtplib.SMTP(
                self.cfg.smtp_host, self.cfg.smtp_port, timeout=10
            ) as server:
                server.login(self.cfg.smtp_user, self.cfg.smtp_password)
                for message in messages:
                    try:
                        server.send_message(self._build_message(message))
                        results.append((True, f"Sent to {message.to}"))
                        logger.info("SMTP: письмо отправлено на %s", message.to)
                    except Exception as exc:  # noqa: BLE001
                        logger.exception(
                            "SMTP: ошибка отправки на %s: %s", message.to, exc
                        )
                        results.append((False, str(exc)))
        except Exception as exc:  # noqa: BLE001
            logger.exception("SMTP: ошибка соединения: %s", exc)
            # Если соединение не установилось, помечаем все письма как неудачные
            results = [(False, f"SMTP connection error: {exc}") for _ in messages]

        return results
