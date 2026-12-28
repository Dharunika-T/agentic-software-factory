from collections.abc import Sequence

from openai import APIError, APIStatusError, OpenAI
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionMessageParam,
    ChatCompletionToolParam,
)

from software_factory.config import LLMConfig


class OpenAICompatibleClient:
    """Model-neutral Factory interface backed by an OpenAI-compatible endpoint."""

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self._client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.timeout_seconds,
            max_retries=0,
        )

    def complete(
        self,
        messages: Sequence[ChatCompletionMessageParam],
        *,
        tools: Sequence[ChatCompletionToolParam] | None = None,
        temperature: float = 0.2,
    ) -> ChatCompletion:
        request = {
            "model": self.config.model,
            "messages": list(messages),
            "temperature": temperature,
        }
        try:
            if tools is None:
                return self._client.chat.completions.create(**request)
            return self._client.chat.completions.create(
                **request,
                tools=list(tools),
                tool_choice="auto",
            )
        except APIError as error:
            if isinstance(error, APIStatusError):
                detail = f"HTTP {error.status_code}"
            else:
                detail = type(error).__name__
            raise RuntimeError(
                f"LLM request failed ({detail}) using model "
                f"{self.config.model!r}."
            ) from error

    def close(self) -> None:
        self._client.close()
