from functools import lru_cache

from ai.llm.client import BaseLLMClient
from infrastructure.config import settings


@lru_cache(maxsize=8)
def _build_client(provider: str) -> BaseLLMClient | None:
    provider = provider.lower()

    if provider == "ollama":
        if not settings.OLLAMA_ENABLED:
            return None
        from ai.llm.providers.ollama_client import OllamaClient

        return OllamaClient(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            timeout=settings.OLLAMA_TIMEOUT,
            max_tokens=settings.DEEPSEEK_MAX_TOKENS,
        )

    if provider == "deepseek" and settings.DEEPSEEK_API_KEY:
        from ai.llm.providers.deepseek_client import DeepSeekClient

        return DeepSeekClient(
            api_key=settings.DEEPSEEK_API_KEY,
            model=settings.DEEPSEEK_MODEL,
            timeout=settings.DEEPSEEK_TIMEOUT,
            max_tokens=settings.DEEPSEEK_MAX_TOKENS,
        )

    # Sin cliente: OracleService usa el fallback local.
    return None


def get_llm_client(provider: str | None = None) -> BaseLLMClient | None:
    """Devuelve un cliente LLM compartido (singleton por proveedor)."""
    return _build_client((provider or settings.LLM_PROVIDER).lower())


def clear_llm_clients() -> None:
    """Limpia la caché de clientes (útil en tests)."""
    _build_client.cache_clear()
