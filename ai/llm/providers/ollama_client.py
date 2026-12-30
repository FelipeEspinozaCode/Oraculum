import asyncio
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
        metadata = metadata or {}
        max_tokens = metadata.get("max_tokens", self.max_tokens)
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
                data = res.json()
                content = (data.get("response") or "").strip()
                cost_controller = metadata.get("cost_controller")
                if cost_controller is not None:
                    tokens = int(data.get("prompt_eval_count") or 0) + int(
                        data.get("eval_count") or 0
                    )
                    if tokens <= 0:
                        tokens = max(1, len(prompt or "") // 4) + int(max_tokens)
                    reservation_id = metadata.get("reservation_id")
                    try:
                        if reservation_id:
                            await asyncio.to_thread(
                                cost_controller.settle, reservation_id, tokens
                            )
                        else:
                            await asyncio.to_thread(
                                cost_controller.update_usage, tokens
                            )
                    except Exception:
                        logger.exception("No se pudo registrar el costo de Ollama")
                logger.info("Respuesta de Ollama recibida.")
                return content
            except Exception as e:
                logger.warning(
                    "Ollama no disponible: %s. ¿Está Ollama ejecutándose?", e
                )
                return None
