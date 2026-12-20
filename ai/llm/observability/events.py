import os
from pathlib import Path

from infrastructure.logging import get_logger

logger = get_logger("llm_usage")

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LOG_PATH = PROJECT_ROOT / "data" / "logs" / "ai_usage.log"


def _default_log_path() -> Path:
    configured = os.getenv("ORACULUM_AI_LOG_PATH")
    return Path(configured) if configured else DEFAULT_LOG_PATH


class LLMEventLogger:
    """
    Logger estructurado para eventos relacionados con LLM.
    Guarda eventos en formato JSONL (un JSON por línea).
    """

    def __init__(self, log_file: str | Path | None = None) -> None:
        self.log_path = Path(log_file) if log_file else _default_log_path()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event_type: str, payload: dict) -> None:
        import json
        from datetime import UTC, datetime

        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event_type,
            **payload,
        }

        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as exc:
            logger.warning("No se pudo escribir el log de IA en %s: %s", self.log_path, exc)
