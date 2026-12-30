import json
import logging
import os
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Dict

from infrastructure.config import settings
from services.security.rate_limit_models import UserRateLimit

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Limitador Singleton con auto-limpieza.
    Evita Memory Leaks eliminando IPs inactivas de la memoria RAM.
    Opcionalmente comparte estado entre workers mediante ORACULUM_RATE_LIMIT_PATH.
    """

    _instance = None
    _instance_lock = Lock()

    def __init__(
        self,
        max_requests: int = 10,
        window_seconds: int = 60,
        storage_path: str | None = None,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.users: Dict[str, UserRateLimit] = {}
        self._users_lock = Lock()
        self.last_cleanup = datetime.now(timezone.utc)
        self.storage_path = (
            Path(storage_path)
            if storage_path
            else (
                Path(settings.RATE_LIMIT_STORAGE_PATH)
                if settings.RATE_LIMIT_STORAGE_PATH
                else None
            )
        )

    @classmethod
    def instance(cls) -> "RateLimiter":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls(
                    max_requests=settings.RATE_LIMIT_MAX_REQUESTS,
                    window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
                )
        return cls._instance

    @classmethod
    def reset(
        cls,
        max_requests: int | None = None,
        window_seconds: int | None = None,
    ) -> "RateLimiter":
        """Reinicia el singleton. Útil para tests y para recargar configuración."""
        with cls._instance_lock:
            cls._instance = cls(
                max_requests=max_requests or settings.RATE_LIMIT_MAX_REQUESTS,
                window_seconds=window_seconds or settings.RATE_LIMIT_WINDOW_SECONDS,
            )
            return cls._instance

    def _cleanup(self):
        """Elimina usuarios que no han tenido actividad en la última ventana."""
        now = datetime.now(timezone.utc)
        # Ejecutar limpieza cada 10 minutos (600 segundos)
        if (now - self.last_cleanup).total_seconds() > 600:
            keys_to_del = []
            for ip, lim in self.users.items():
                # Si el tiempo desde su última petición supera la ventana,
                # es candidato a borrado.
                inactivity = (now - lim.last_request).total_seconds()
                if inactivity > self.window_seconds:
                    keys_to_del.append(ip)

            for ip in keys_to_del:
                del self.users[ip]

            self.last_cleanup = now
            logger.info(
                "Limpieza de RateLimiter: %d usuarios eliminados de RAM.",
                len(keys_to_del),
            )

    def _check_memory(self, user_id: str) -> bool:
        with self._users_lock:
            self._cleanup()
            if user_id not in self.users:
                self.users[user_id] = UserRateLimit(
                    self.max_requests, self.window_seconds
                )
            return self.users[user_id].allow_request()

    @contextmanager
    def _file_lock(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.storage_path.with_name(self.storage_path.name + ".lock")
        deadline = time.monotonic() + 5
        fd = None
        while True:
            try:
                fd = os.open(
                    str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY
                )
                os.write(fd, str(os.getpid()).encode("ascii"))
                break
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(lock_path) > 30:
                        os.remove(lock_path)
                        continue
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError("No se pudo adquirir el lock del rate limit")
                time.sleep(0.005)
        try:
            yield
        finally:
            try:
                if fd is not None:
                    os.close(fd)
            except OSError:
                pass
            try:
                os.remove(lock_path)
            except OSError:
                pass

    def _read_store(self) -> dict:
        try:
            if not self.storage_path.exists():
                return {}
            with self.storage_path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return data
        except Exception:
            logger.exception("No se pudo leer el almacén compartido de rate limit")
        return {}

    def _write_store(self, data: dict) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.storage_path.parent),
            prefix=".ratelimit_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.storage_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def _check_file(self, user_id: str) -> bool:
        with self._users_lock:
            with self._file_lock():
                now = time.time()
                entries = self._read_store()
                stale_after = max(600, self.window_seconds * 2)
                entries = {
                    key: entry
                    for key, entry in entries.items()
                    if isinstance(entry, dict)
                    and now - float(entry.get("last_request", 0)) <= stale_after
                }
                entry = entries.get(user_id)
                if (
                    entry is None
                    or now - float(entry.get("window_start", 0))
                    > self.window_seconds
                ):
                    entry = {"count": 0, "window_start": now, "last_request": now}
                entry["last_request"] = now
                allowed = int(entry.get("count", 0)) < self.max_requests
                if allowed:
                    entry["count"] = int(entry.get("count", 0)) + 1
                entries[user_id] = entry
                self._write_store(entries)
                return allowed

    def check(self, user_id: str) -> bool:
        """Verifica si el usuario puede realizar la petición."""
        if self.storage_path is not None:
            return self._check_file(user_id)
        return self._check_memory(user_id)
