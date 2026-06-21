"""Хранение метрик обращений в JSON-файлах."""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict


class MetricsRepository:
    """Агрегирует счётчики обращений по дням в JSON-файлах."""

    def __init__(self, metrics_dir: str) -> None:
        self.metrics_dir = metrics_dir
        os.makedirs(metrics_dir, exist_ok=True)
        self._lock = threading.Lock()

    def _file_for_day(self, day: str) -> str:
        return os.path.join(self.metrics_dir, f"{day}.json")

    def _today(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _read_day(self, day: str) -> Dict[str, Any]:
        path = self._file_for_day(day)
        if not os.path.exists(path):
            return {
                "date": day,
                "total": 0,
                "success": 0,
                "validation_errors": 0,
                "rate_limited": 0,
                "upstream_errors": 0,
                "server_errors": 0,
                "ai_fallback": 0,
            }
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Гарантируем наличие всех ключей
            for key in (
                "total",
                "success",
                "validation_errors",
                "rate_limited",
                "upstream_errors",
                "server_errors",
                "ai_fallback",
            ):
                data.setdefault(key, 0)
            return data
        except (json.JSONDecodeError, OSError):
            return {
                "date": day,
                "total": 0,
                "success": 0,
                "validation_errors": 0,
                "rate_limited": 0,
                "upstream_errors": 0,
                "server_errors": 0,
                "ai_fallback": 0,
            }

    def _write_day(self, day: str, data: Dict[str, Any]) -> None:
        path = self._file_for_day(day)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def increment(self, **fields: int) -> None:
        """Увеличивает указанные счётчики за сегодня."""
        with self._lock:
            day = self._today()
            data = self._read_day(day)
            data["total"] = data.get("total", 0) + 1
            for key, value in fields.items():
                data[key] = data.get(key, 0) + value
            self._write_day(day, data)

    def get_summary(self) -> Dict[str, Any]:
        """Возвращает сводку за сегодня и за всё время."""
        with self._lock:
            today = self._today()
            today_data = self._read_day(today)
            totals: Dict[str, int] = {
                "total": 0,
                "success": 0,
                "validation_errors": 0,
                "rate_limited": 0,
                "upstream_errors": 0,
                "server_errors": 0,
                "ai_fallback": 0,
            }
            for name in sorted(os.listdir(self.metrics_dir)):
                if not name.endswith(".json"):
                    continue
                day = name[:-5]
                data = self._read_day(day)
                for key in totals.keys():
                    totals[key] += data.get(key, 0)
            return {
                "today": today_data,
                "all_time": totals,
                "days_tracked": len(
                    [n for n in os.listdir(self.metrics_dir) if n.endswith(".json")]
                ),
            }
