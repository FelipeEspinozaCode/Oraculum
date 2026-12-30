import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from infrastructure.logging import get_logger

logger = get_logger("BudgetManager")

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BudgetManager:
    _lock = threading.RLock()
    RESERVATION_TTL_SECONDS = 900

    def __init__(self, storage_path: str | Path | None = None):
        if storage_path is not None:
            resolved = Path(storage_path)
        else:
            configured = os.getenv("ORACULUM_BUDGET_PATH")
            resolved = (
                Path(configured)
                if configured
                else PROJECT_ROOT / "data" / "budget_usage.json"
            )
        self.storage_path = resolved

    def _today(self) -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def _empty_state(self) -> dict:
        return {"date": self._today(), "total_spent": 0.0, "reservations": {}}

    @contextmanager
    def _file_lock(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.storage_path.with_name(self.storage_path.name + ".lock")
        deadline = time.monotonic() + 15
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
                    raise TimeoutError("No se pudo adquirir el lock del presupuesto")
                time.sleep(0.01)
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

    @contextmanager
    def _locked(self):
        with self._lock:
            with self._file_lock():
                yield

    def _read(self) -> dict:
        try:
            if not self.storage_path.exists():
                return self._empty_state()
            with self.storage_path.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict) or raw.get("date") != self._today():
                return self._empty_state()
            total_spent = float(raw.get("total_spent", 0.0) or 0.0)
            raw_reservations = raw.get("reservations") or {}
            reservations: dict[str, dict] = {}
            now = time.time()
            if isinstance(raw_reservations, dict):
                for rid, entry in raw_reservations.items():
                    if isinstance(entry, dict):
                        amount = float(entry.get("amount", 0.0) or 0.0)
                        created_at = float(entry.get("created_at", now) or now)
                    else:
                        amount = float(entry or 0.0)
                        created_at = now
                    if now - created_at <= self.RESERVATION_TTL_SECONDS:
                        reservations[str(rid)] = {
                            "amount": max(0.0, amount),
                            "created_at": created_at,
                        }
            return {
                "date": self._today(),
                "total_spent": round(max(0.0, total_spent), 8),
                "reservations": reservations,
            }
        except Exception:
            logger.exception(
                "No se pudo leer el presupuesto; se reinicia el contador diario"
            )
            return self._empty_state()

    def _write(self, data: dict):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.storage_path.parent), prefix=".budget_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.storage_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    @staticmethod
    def _pending_total(data: dict) -> float:
        reservations = data.get("reservations") or {}
        return sum(
            float(entry.get("amount", 0.0) or 0.0)
            for entry in reservations.values()
            if isinstance(entry, dict)
        )

    def reserve(
        self, reservation_id: str, estimated_cost: float, daily_limit: float
    ) -> bool:
        """Reserva cupo de forma atómica antes de llamar al proveedor."""
        amount = max(0.0, float(estimated_cost))
        with self._locked():
            data = self._read()
            projected = (
                data["total_spent"] + self._pending_total(data) + amount
            )
            if projected > float(daily_limit) + 1e-9:
                return False
            data["reservations"][str(reservation_id)] = {
                "amount": round(amount, 8),
                "created_at": time.time(),
            }
            self._write(data)
            return True

    def settle(self, reservation_id: str, actual_cost: float) -> None:
        """Convierte una reserva en gasto real (o registra gasto sin reserva)."""
        cost = max(0.0, float(actual_cost))
        with self._locked():
            data = self._read()
            data["reservations"].pop(str(reservation_id), None)
            data["total_spent"] = round(data["total_spent"] + cost, 8)
            self._write(data)
            logger.info(
                "Presupuesto actualizado: $%.6f gastados hoy (total $%.6f).",
                cost,
                data["total_spent"],
            )

    def release(self, reservation_id: str) -> bool:
        """Libera una reserva sin cargarla al presupuesto."""
        with self._locked():
            data = self._read()
            removed = data["reservations"].pop(str(reservation_id), None)
            if removed is not None:
                self._write(data)
                return True
            return False

    def get_total_spent(self) -> float:
        with self._locked():
            return float(self._read()["total_spent"])

    def can_afford(self, estimated_cost: float, daily_limit: float) -> bool:
        with self._locked():
            data = self._read()
            projected = (
                data["total_spent"]
                + self._pending_total(data)
                + max(0.0, float(estimated_cost))
            )
            return projected <= float(daily_limit) + 1e-9

    def record_cost(self, cost: float):
        with self._locked():
            data = self._read()
            data["total_spent"] = round(
                data["total_spent"] + max(0.0, float(cost)), 8
            )
            self._write(data)
            logger.info(
                "Presupuesto actualizado: $%.6f gastados hoy (total $%.6f).",
                max(0.0, float(cost)),
                data["total_spent"],
            )
