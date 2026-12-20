import logging

import httpx

from ai.llm.client import BaseLLMClient

logger = logging.getLogger(__name__)


class OllamaClient(BaseLLMClient):
    def __init__(
        self,
        model: str,
        base_url: str = "http://localhost:11434",
        timeout: float = 15.0,
        max_tokens: int = 800,
    ):
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.url = f"{base_url}/api/generate"

    async def generate(self, prompt: str, metadata: dict = None) -> str:
        max_tokens = (metadata or {}).get("max_tokens", self.max_tokens)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                res = await client.post(
                    self.url,
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"num_predict": max_tokens},
                    },
                )
                res.raise_for_status()
                logger.info("Respuesta de Ollama recibida.")
                return res.json().get("response", "").strip()
            except Exception as e:
                logger.warning(
                    "Ollama no disponible: %s. ¿Está Ollama ejecutándose?", e
                )
                return None
