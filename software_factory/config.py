import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

FACTORY_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(FACTORY_ROOT / ".env", override=False)


@dataclass(frozen=True)
class LLMConfig:
    api_key: str = field(repr=False)
    model: str
    base_url: str | None = None
    timeout_seconds: float = 45.0

    @classmethod
    def from_environment(cls) -> "LLMConfig":
        api_key = os.getenv("FACTORY_LLM_API_KEY", "").strip()
        model = os.getenv("FACTORY_LLM_MODEL", "").strip()
        base_url = os.getenv("FACTORY_LLM_BASE_URL", "").strip() or None

        if not api_key:
            raise RuntimeError(
                "FACTORY_LLM_API_KEY is missing. Configure it in the Extended "
                "Agent .env file or the process environment."
            )
        if not model:
            raise RuntimeError(
                "FACTORY_LLM_MODEL is missing. Set the model ID supported by "
                "your configured provider."
            )
        if base_url is not None and not base_url.startswith(("https://", "http://")):
            raise ValueError("FACTORY_LLM_BASE_URL must be an HTTP(S) URL.")

        return cls(api_key=api_key, model=model, base_url=base_url)
