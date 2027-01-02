import os

from dotenv import load_dotenv

load_dotenv()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


_PLACEHOLDER_SECRET_KEYS = {
    "tu_clave_secreta_de_al_menos_32_caracteres",
    "change-me",
    "changeme",
    "your-secret-key",
    "your_secret_key",
    "secret-key",
    "secret_key",
}
_PLACEHOLDER_SECRET_MARKERS = (
    "tu_clave_secreta",
    "cambia_esta_clave",
    "change-me",
    "changeme",
    "change_me",
    "your-secret-key",
    "your_secret_key",
    "secret-key",
    "secret_key",
    "please-change",
    "replace-me",
    "placeholder",
)
_MIN_SECRET_DISTINCT_CHARS = 8


def _is_repeated_pattern(key: str) -> bool:
    for period in range(1, len(key) // 2 + 1):
        if key == (key[:period] * (len(key) // period + 1))[: len(key)]:
            return True
    return False


def _validate_secret_key(value: str) -> str:
    key = (value or "").strip()
    if not key:
        raise RuntimeError(
            "FATAL: No se encontro ORACULUM_SECRET_KEY en el archivo .env"
        )
    if len(key) < 32:
        raise RuntimeError(
            "FATAL: ORACULUM_SECRET_KEY debe tener al menos 32 caracteres."
        )
    lowered = key.lower()
    if lowered in _PLACEHOLDER_SECRET_KEYS or any(
        marker in lowered for marker in _PLACEHOLDER_SECRET_MARKERS
    ):
        raise RuntimeError(
            "FATAL: ORACULUM_SECRET_KEY usa un valor de ejemplo; genera una clave aleatoria."
        )
    if (
        len(set(key)) < _MIN_SECRET_DISTINCT_CHARS
        or _is_repeated_pattern(lowered)
    ):
        raise RuntimeError(
            "FATAL: ORACULUM_SECRET_KEY tiene poca entropía; genera una clave aleatoria."
        )
    return key


class Settings:
    PROJECT_NAME: str = "Oraculum"
    VERSION: str = "1.0.0"

    # --- SEGURIDAD ---
    SECRET_KEY: str = _validate_secret_key(os.getenv("ORACULUM_SECRET_KEY") or "")

    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ORACULUM_ACCESS_TOKEN_EXPIRE_MINUTES", "10080")
    )

    # --- CORS / HOSTS ---
    ALLOWED_ORIGINS: list[str] = _env_list(
        "ALLOWED_ORIGINS",
        [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
    )
    ALLOWED_HOSTS: list[str] = _env_list(
        "ALLOWED_HOSTS", ["localhost", "127.0.0.1", "testserver"]
    )
    ENABLE_DOCS: bool = _env_bool("ENABLE_DOCS", True)

    # --- LÍMITES DE ENTRADA ---
    MAX_REQUEST_BODY_BYTES: int = int(
        os.getenv("ORACULUM_MAX_REQUEST_BODY_BYTES", str(64 * 1024))
    )

    # --- RATE LIMIT ---
    RATE_LIMIT_MAX_REQUESTS: int = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "60"))
    RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
    RATE_LIMIT_STORAGE_PATH: str | None = os.getenv("ORACULUM_RATE_LIMIT_PATH") or None

    # --- LLM PROVIDERS ---
    LLM_PROVIDER: str = os.getenv("ORACULUM_LLM_PROVIDER", "deepseek").lower()
    DEEPSEEK_API_KEY: str | None = os.getenv("DEEPSEEK_API_KEY")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    DEEPSEEK_TIMEOUT: float = float(os.getenv("DEEPSEEK_TIMEOUT", "20"))
    DEEPSEEK_MAX_TOKENS: int = int(os.getenv("DEEPSEEK_MAX_TOKENS", "800"))

    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "deepseek-v3.1:671b-cloud")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_TIMEOUT: float = float(os.getenv("OLLAMA_TIMEOUT", "15"))
    OLLAMA_ENABLED: bool = _env_bool("OLLAMA_ENABLED", False)

    # --- PRESUPUESTO IA ---
    MAX_DAILY_BUDGET: float = float(os.getenv("MAX_DAILY_BUDGET", "5.0"))
    DEEPSEEK_COST_PER_1K: float = float(
        os.getenv("DEEPSEEK_COST_PER_1K", "0.0002")
    )
    # Por defecto se usa la misma tarifa para que el presupuesto también
    # contabilice y limite proveedores alternativos (p. ej. Ollama).
    OLLAMA_COST_PER_1K: float = float(
        os.getenv("OLLAMA_COST_PER_1K", str(DEEPSEEK_COST_PER_1K))
    )

    # --- CACHÉ EN MEMORIA ---
    CACHE_MAX_ENTRIES: int = int(os.getenv("ORACULUM_CACHE_MAX_ENTRIES", "1024"))

    # --- ADMINISTRACIÓN ---
    # Usuarios autorizados para /api/internal/metrics. Vacío = deshabilitado.
    ADMIN_USERS: list[str] = [
        user.lower() for user in _env_list("ORACULUM_ADMIN_USERS", [])
    ]

    # --- PAGOS (fail-closed) ---
    # Vacío o desconocido: checkout 503 y webhook 404, sin acreditar créditos.
    PAYMENTS_PROVIDER: str = (os.getenv("PAYMENTS_PROVIDER") or "").strip().lower()

    # --- OBSERVABILIDAD ---
    METRICS_RETENTION_DAYS: int = int(os.getenv("METRICS_RETENTION_DAYS", "7"))


settings = Settings()
