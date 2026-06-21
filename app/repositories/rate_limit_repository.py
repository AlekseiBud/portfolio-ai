"""Файловое хранилище для rate limiting (sliding window)."""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Dict


class RateLimitRepository:
    """Хранит состояние rate-limit по ключу (например, IP) в JSON-файлах.

    Реализует алгоритм скользящего окна: для каждого ключа хранится
    список unix-timestamp последних запросов. При каждой проверке мы
    удаляем устаревшие метки и сравниваем длину с лимитом.
    """

    def __init__(self, storage_dir: str) -> None:
        self.storage_dir = storage_dir
        os.makedirs(storage_dir, exist_ok=True)
        self._lock = threading.Lock()

    def _safe_key(self, key: str) -> str:
        return "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in key)

    def _path(self, key: str) -> str:
        return os.path.join(self.storage_dir, f"{self._safe_key(key)}.json")

    def _read(self, key: str) -> Dict:
        path = self._path(key)
        if not os.path.exists(path):
            return {"timestamps": []}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"timestamps": []}

    def _write(self, key: str, data: Dict) -> None:
        path = self._path(key)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)

    def hit(self, key: str, *, limit: int, window_seconds: int) -> Dict[str, int]:
        """Регистрирует запрос и возвращает {allowed, remaining, retry_after}."""
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            data = self._read(key)
            timestamps = [t for t in data.get("timestamps", []) if t > cutoff]

            if len(timestamps) >= limit:
                retry_after = max(1, int(window_seconds - (now - timestamps[0])))
                self._write(key, {"timestamps": timestamps})
                return {"allowed": 0, "remaining": 0, "retry_after": retry_after}

            timestamps.append(now)
            self._write(key, {"timestamps": timestamps})
            return {
                "allowed": 1,
                "remaining": max(0, limit - len(timestamps)),
                "retry_after": 0,
            }

    def count_active_keys(self) -> int:
        return len(
            [name for name in os.listdir(self.storage_dir) if name.endswith(".json")]
        )

    def reset(self, key: str) -> None:
        path = self._path(key)
        if os.path.exists(path):
            os.remove(path)
