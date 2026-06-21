"""Конфигурация приложения, загружаемая из переменных окружения."""
import os
from dataclasses import dataclass, field
from typing import List


def _split_csv(value: str) -> List[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Config:
    # --- HTTP ---
    host: str = "0.0.0.0"
    port: int = 5000
    debug: bool = False

    # --- CORS ---
    allowed_origins: List[str] = field(default_factory=lambda: ["*"])

    # --- Rate limiting ---
    rate_limit_requests: int = 6
    rate_limit_window_seconds: int = 60

    # --- SMTP ---
    smtp_host: str = "smtp.yandex.ru"
    smtp_port: int = 465
    smtp_secure: bool = True
    smtp_user: str = ""
    smtp_password: str = ""
    from_email: str = ""
    owner_email: str = ""

    # --- YandexGPT (OpenAI-совместимый эндпоинт) ---
    yc_api_key: str = ""
    yc_folder_id: str = ""
    yandex_model: str = "yandexgpt/latest"
    yandexgpt_base_url: str = "https://ai.api.cloud.yandex.net/v1"
    ai_timeout_seconds: float = 15.0

    # --- Хранилище ---
    data_dir: str = "data"

    # --- Сервис ---
    service_name: str = "portfolio-ai-backend"


def _bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def load_config() -> Config:
    """Читает переменные окружения и возвращает объект Config."""
    origins_env = os.getenv("ALLOWED_ORIGINS", "*")
    origins = _split_csv(origins_env) if origins_env != "*" else ["*"]

    return Config(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5000")),
        debug=_bool(os.getenv("DEBUG"), False),
        allowed_origins=origins,
        rate_limit_requests=int(os.getenv("RATE_LIMIT_REQUESTS", "6")),
        rate_limit_window_seconds=int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")),
        smtp_host=os.getenv("SMTP_HOST", "smtp.yandex.ru"),
        smtp_port=int(os.getenv("SMTP_PORT", "465")),
        smtp_secure=_bool(os.getenv("SMTP_SECURE"), True),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        from_email=os.getenv("FROM_EMAIL", ""),
        owner_email=os.getenv("OWNER_EMAIL", ""),
        yc_api_key=os.getenv("YC_API_KEY", ""),
        yc_folder_id=os.getenv("YC_FOLDER_ID", ""),
        yandex_model=os.getenv("YANDEX_MODEL", "yandexgpt/latest"),
        yandexgpt_base_url=os.getenv(
            "YANDEXGPT_BASE_URL", "https://ai.api.cloud.yandex.net/v1"
        ),
        ai_timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "15")),
        data_dir=os.getenv("DATA_DIR", "data"),
        service_name=os.getenv("SERVICE_NAME", "portfolio-ai-backend"),
    )
