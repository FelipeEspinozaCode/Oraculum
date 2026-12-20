from ai.llm.budget import BudgetManager
from infrastructure.config import settings


class CostController:
    def __init__(self):
        self.budget_manager = BudgetManager()
        self.daily_limit = settings.MAX_DAILY_BUDGET
        # Coste por token derivado de la configuración (por 1K tokens).
        self.cost_per_token = settings.DEEPSEEK_COST_PER_1K / 1000

    def check_request(self, estimated_tokens: int = 500) -> bool:
        estimated_cost = estimated_tokens * self.cost_per_token
        return self.budget_manager.can_afford(estimated_cost, self.daily_limit)

    def update_usage(self, actual_tokens: int):
        actual_cost = actual_tokens * self.cost_per_token
        self.budget_manager.record_cost(actual_cost)
