import os
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from pathlib import Path


def microdollars(value):
    return int((Decimal(str(value)) * 1_000_000).to_integral_value(rounding=ROUND_CEILING))


@dataclass(frozen=True)
class Settings:
    database: str = "data/company-brain.sqlite3"
    mode: str = "demo"
    region: str = "eu-north-1"
    model_id: str = ""
    input_price: Decimal = Decimal("0")
    output_price: Decimal = Decimal("0")
    task_budget: int = 1_000_000
    daily_budget: int = 20_000_000
    max_calls: int = 8
    max_tools: int = 6
    max_output_tokens: int = 2048
    max_input_tokens: int = 16000
    max_seconds: int = 300
    lease_seconds: int = 30
    allowed_tools: tuple = ("calculate", "save_document")

    @classmethod
    def from_env(cls):
        settings = cls(
            database=os.getenv("BRAIN_DATABASE", "data/company-brain.sqlite3"),
            mode=os.getenv("BRAIN_MODEL_MODE", "demo"),
            region=os.getenv("AWS_REGION", "eu-north-1"),
            model_id=os.getenv("BEDROCK_MODEL_ID", ""),
            input_price=Decimal(os.getenv("BEDROCK_INPUT_USD_PER_MILLION", "0")),
            output_price=Decimal(os.getenv("BEDROCK_OUTPUT_USD_PER_MILLION", "0")),
            task_budget=microdollars(os.getenv("BRAIN_TASK_BUDGET_USD", "1")),
            daily_budget=microdollars(os.getenv("BRAIN_DAILY_BUDGET_USD", "20")),
            max_calls=int(os.getenv("BRAIN_MAX_MODEL_CALLS", "8")),
            max_tools=int(os.getenv("BRAIN_MAX_TOOL_CALLS", "6")),
            max_output_tokens=int(os.getenv("BRAIN_MAX_OUTPUT_TOKENS", "2048")),
            max_input_tokens=int(os.getenv("BRAIN_MAX_INPUT_TOKENS", "16000")),
            max_seconds=int(os.getenv("BRAIN_MAX_SECONDS", "300")),
            allowed_tools=tuple(filter(None, os.getenv("BRAIN_ALLOWED_TOOLS", "calculate,save_document").split(","))),
        )
        if settings.mode not in ("demo", "bedrock"):
            raise ValueError("BRAIN_MODEL_MODE must be demo or bedrock")
        if any(value <= 0 for value in (
            settings.task_budget, settings.daily_budget, settings.max_calls,
            settings.max_tools, settings.max_output_tokens, settings.max_input_tokens,
            settings.max_seconds,
        )):
            raise ValueError("Budgets and execution limits must be positive")
        if settings.mode == "bedrock" and (
            not settings.model_id or not settings.input_price.is_finite()
            or not settings.output_price.is_finite()
            or settings.input_price <= 0 or settings.output_price <= 0
        ):
            raise ValueError("Bedrock requires a model ID and positive, finite configured token prices")
        return settings

    def initialize_directory(self):
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
