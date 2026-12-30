import uuid

from ai.llm.budget import BudgetManager
from infrastructure.config import settings


class CostController:
    def __init__(
        self,
        provider: str = "deepseek",
        storage_path: str | None = None,
        daily_limit: float | None = None,
        cost_per_1k: float | None = None,
    ):
        self.provider = (provider or "deepseek").lower()
        self.budget_manager = BudgetManager(storage_path)
        self.daily_limit = (
            settings.MAX_DAILY_BUDGET if daily_limit is None else float(daily_limit)
        )
        provider_rates = {
            "deepseek": settings.DEEPSEEK_COST_PER_1K,
            "ollama": settings.OLLAMA_COST_PER_1K,
        }
        rate_per_1k = (
            provider_rates.get(self.provider, settings.DEEPSEEK_COST_PER_1K)
            if cost_per_1k is None
            else float(cost_per_1k)
        )
        # Coste por token derivado de la configuración (por 1K tokens).
        self.cost_per_token = rate_per_1k / 1000.0
        self._pending_reservations: list[str] = []

    @staticmethod
    def estimate_tokens(prompt: str, max_tokens: int) -> int:
        prompt_tokens = max(1, len(prompt or "") // 4)
        return prompt_tokens + max(0, int(max_tokens))

    def estimate_cost(self, estimated_tokens: int) -> float:
        return max(0, int(estimated_tokens)) * self.cost_per_token

    def reserve(
        self, estimated_tokens: int = 500, reservation_id: str | None = None
    ) -> str | None:
        """Reserva cupo atómicamente; devuelve el id o None si no hay presupuesto."""
        rid = reservation_id or uuid.uuid4().hex
        amount = self.estimate_cost(estimated_tokens)
        if self.budget_manager.reserve(rid, amount, self.daily_limit):
            return rid
        return None

    def settle(self, reservation_id: str, actual_tokens: int) -> None:
        self.budget_manager.settle(
            reservation_id, self.estimate_cost(actual_tokens)
        )

    def release(self, reservation_id: str) -> bool:
        return self.budget_manager.release(reservation_id)

    def check_request(self, estimated_tokens: int = 500) -> bool:
        reservation_id = self.reserve(estimated_tokens)
        if reservation_id is None:
            return False
        self._pending_reservations.append(reservation_id)
        return True

    def update_usage(self, actual_tokens: int):
        if self._pending_reservations:
            reservation_id = self._pending_reservations.pop(0)
            self.settle(reservation_id, actual_tokens)
        else:
            self.budget_manager.record_cost(self.estimate_cost(actual_tokens))
