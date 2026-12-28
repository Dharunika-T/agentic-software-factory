import json
from dataclasses import dataclass
from json import JSONDecodeError

from openai.types.chat import ChatCompletionMessageParam

from software_factory.llm import OpenAICompatibleClient

EVALUATOR_PROMPT = """Review whether the generated project inventory and builder report
appear to satisfy the user's request. Base findings only on the supplied request,
file list, and report; do not claim to have executed or inspected source code that
was not provided. Return exactly one JSON object with string fields:
{"verdict":"complete" or "needs_work","reason":"brief evidence-based reason",
"guidance":"one actionable repair instruction, empty if complete"}.
This is a completeness and report-consistency check, not proof the project works."""


@dataclass(frozen=True)
class Evaluation:
    verdict: str
    reason: str
    guidance: str


def evaluate_project(
    llm: OpenAICompatibleClient,
    task: str,
    files: list[str],
    builder_report: str,
) -> Evaluation:
    messages: list[ChatCompletionMessageParam] = [
        {"role": "system", "content": EVALUATOR_PROMPT},
        {
            "role": "user",
            "content": (
                f"User request:\n{task[:8_000]}\n\n"
                f"Generated file inventory:\n{chr(10).join(files)[:8_000]}\n\n"
                f"Builder report:\n{builder_report[:8_000]}"
            ),
        },
    ]
    completion = llm.complete(messages, temperature=0)
    if not completion.choices:
        raise RuntimeError("The project evaluator returned no completion choices.")
    response = completion.choices[0].message.content
    if response is None:
        raise RuntimeError("The project evaluator returned an empty response.")
    try:
        result = json.loads(response)
    except JSONDecodeError as error:
        raise RuntimeError("The project evaluator returned invalid JSON.") from error
    if not isinstance(result, dict) or set(result) != {
        "verdict",
        "reason",
        "guidance",
    }:
        raise RuntimeError("The project evaluator returned an unexpected response shape.")
    if not isinstance(result["verdict"], str) or result["verdict"] not in {
        "complete",
        "needs_work",
    }:
        raise RuntimeError("The project evaluator returned an unknown verdict.")
    if not all(
        isinstance(result[field], str) for field in ("reason", "guidance")
    ):
        raise RuntimeError("The project evaluator reason and guidance must be strings.")
    return Evaluation(
        verdict=result["verdict"],
        reason=result["reason"],
        guidance=result["guidance"],
    )
