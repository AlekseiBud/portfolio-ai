"""Валидация и санитизация данных формы обратной связи."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

from ..errors import ValidationError

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
# Разрешаем +, скобки, пробелы, дефисы. Длина 7-20 цифр.
PHONE_RE = re.compile(r"^[+()\-\s\d]{7,20}$")
# Запрещаем управляющие символы и явные теги
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass
class ContactData:
    name: str
    phone: str
    email: str
    comment: str


def _is_str(value: Any) -> bool:
    return isinstance(value, str)


def _clean(value: str) -> str:
    """Удаляет управляющие символы и схлопывает пробелы."""
    value = CONTROL_CHARS_RE.sub("", value)
    return value.strip()


def _truncate(value: str, max_len: int) -> str:
    return value if len(value) <= max_len else value[:max_len]


def validate_contact_payload(payload: Any) -> ContactData:
    """Проверяет и нормализует тело запроса POST /api/contact.

    Бросает ValidationError со списком ошибок, если что-то не так.
    """
    errors: List[Dict[str, str]] = []

    if not isinstance(payload, dict):
        raise ValidationError(
            "Тело запроса должно быть JSON-объектом",
            details={"errors": [{"field": "_root", "message": "expected_object"}]},
        )

    name_raw = payload.get("name", "")
    phone_raw = payload.get("phone", "")
    email_raw = payload.get("email", "")
    comment_raw = payload.get("comment", "")

    name = _clean(name_raw) if _is_str(name_raw) else ""
    phone = _clean(phone_raw) if _is_str(phone_raw) else ""
    email = _clean(email_raw).lower() if _is_str(email_raw) else ""
    comment = _clean(comment_raw) if _is_str(comment_raw) else ""

    if not name:
        errors.append({"field": "name", "message": "Имя обязательно"})
    elif len(name) < 2:
        errors.append({"field": "name", "message": "Имя слишком короткое"})
    elif len(name) > 100:
        errors.append({"field": "name", "message": "Имя слишком длинное (макс. 100)"})

    if not phone:
        errors.append({"field": "phone", "message": "Телефон обязателен"})
    elif not PHONE_RE.match(phone):
        errors.append({"field": "phone", "message": "Некорректный формат телефона"})
    else:
        # Доп. проверка: минимум 7 цифр
        digits = sum(1 for c in phone if c.isdigit())
        if digits < 7:
            errors.append({"field": "phone", "message": "Слишком мало цифр в телефоне"})

    if not email:
        errors.append({"field": "email", "message": "Email обязателен"})
    elif len(email) > 254 or not EMAIL_RE.match(email):
        errors.append({"field": "email", "message": "Некорректный формат email"})

    if not comment:
        errors.append({"field": "comment", "message": "Комментарий обязателен"})
    elif len(comment) < 5:
        errors.append({"field": "comment", "message": "Комментарий слишком короткий"})
    elif len(comment) > 5000:
        errors.append({"field": "comment", "message": "Комментарий слишком длинный (макс. 5000)"})

    if errors:
        raise ValidationError(
            "Ошибки валидации полей формы",
            details={"errors": errors},
        )

    return ContactData(
        name=_truncate(name, 100),
        phone=_truncate(phone, 20),
        email=_truncate(email, 254),
        comment=_truncate(comment, 5000),
    )
