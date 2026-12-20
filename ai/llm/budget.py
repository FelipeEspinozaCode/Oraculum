import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from infrastructure.logging import get_logger

logger = get_logger("BudgetManager")

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BudgetManager:
    _lock = threading.RLock()

    def __init__(self, storage_path: str | Path | None = None):
        self.storage_path = (
            Path(storage_path)
            if storage_path
            else PROJECT_ROOT / "data" / "budget_usage.json"
        )
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_storage_exists()

    def _today(self) -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def _ensure_storage_exists(self):
        with self._lock:
            if not self.storage_path.exists():
                self._write({"date": self._today(), "total_spent": 0.0})

    def _read(self) -> dict:
        try:
            if not self.storage_path.exists():
                return {"date": self._today(), "total_spent": 0.0}
            with self.storage_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("date") != self._today():
                return {"date": self._today(), "total_spent": 0.0}
            data.setdefault("total_spent", 0.0)
            return data
        except Exception:
            logger.exception("No se pudo leer el presupuesto; se reinicia el contador diario")
            return {"date": self._today(), "total_spent": 0.0}

    def _write(self, data: dict):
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

    def can_afford(self, estimated_cost: float, daily_limit: float) -> bool:
        with self._lock:
            data = self._read()
            return (data["total_spent"] + estimated_cost) <= daily_limit

    def record_cost(self, cost: float):
        with self._lock:
            data = self._read()
            data["total_spent"] = round(data["total_spent"] + cost, 8)
            self._write(data)
            logger.info(
                "Presupuesto actualizado: $%.6f gastados hoy (total $%.6f).",
                cost,
                data["total_spent"],
            )
