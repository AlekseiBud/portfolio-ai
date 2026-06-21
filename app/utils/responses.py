"""Утилиты для построения JSON-ответов."""
from typing import Any, Dict, Tuple

from flask import Response, jsonify


def json_response(data: Dict[str, Any], status: int = 200) -> Tuple[Response, int]:
    """Возвращает кортеж (response, status) для удобства return из view."""
    return jsonify(data), status
