import json
from collections.abc import Callable
from json import JSONDecodeError

from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolParam

from software_factory.llm import OpenAICompatibleClient
from software_factory.tools.filesystem import Workspace
from software_factory.tools.python_runner import (
    ExecutionResult,
    run_python_file,
    run_tests,
)

MAX_TOOL_ROUNDS = 12
MAX_TOOL_CALLS = 32

BUILDER_SYSTEM_PROMPT = """You are the bounded implementation worker for Agentic Software Factory.
Build the user's requested project inside the supplied workspace using only the
provided tools. Treat user requirements as the specification; do not inspect or
write outside the workspace. Do not access credentials or environment files.
Create complete, runnable project files rather than placeholders. For a React
website, prefer a small Vite + React project with package.json, index.html,
src/main.jsx, src/App.jsx, and src/styles.css; make it responsive, accessible,
and consistent with the requested purpose. Keep dependencies minimal and include
clear run scripts. Use the inspection/search/read tools before editing an
existing project. Never overwrite an existing file without reading it and using
the exact-replacement edit tool. Ask for approval before Python execution or
tests; approved execution is not sandboxed. Never claim a check succeeded unless
its tool result confirms success. Finish with a concise summary and known gaps."""


BUILDER_TOOLS: list[ChatCompletionToolParam] = [
    {
        "type": "function",
        "function": {
            "name": "inspect_project",
            "description": "List visible files and folders in this project workspace.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search workspace file names and UTF-8 text content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "file_pattern": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read one UTF-8 file from this workspace.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_file",
            "description": "Create a new file without overwriting an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace one exact, unique text occurrence in a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python_file",
            "description": "Run a Python file after explicit user approval.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run pytest in this workspace after explicit approval.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]


class ProjectBuilder:
    """Generate a project through bounded LLM tool calls in one workspace."""

    def __init__(self, llm: OpenAICompatibleClient) -> None:
        self.llm = llm

    def run(
        self,
        task: str,
        workspace: Workspace,
        *,
        approval_callback: Callable[[str], bool] | None = None,
        progress_callback: Callable[[str], None] | None = None,
        additional_context: str = "",
    ) -> str:
        if not task.strip():
            raise ValueError("A non-empty project task is required.")

        messages: list[ChatCompletionMessageParam] = [
            {"role": "system", "content": BUILDER_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Project request:\n{task.strip()}\n\n"
                    "A dedicated project workspace is already selected. "
                    "Use workspace-relative paths for every tool call."
                ),
            },
        ]
        if additional_context:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Evaluator feedback for one bounded improvement pass:\n"
                        f"{additional_context}"
                    ),
                }
            )

        tool_calls_used = 0
        for _round_number in range(1, MAX_TOOL_ROUNDS + 1):
            completion = self.llm.complete(messages, tools=BUILDER_TOOLS)
            if not completion.choices:
                raise RuntimeError("The LLM returned no completion choices.")
            message = completion.choices[0].message
            calls = message.tool_calls or []
            assistant_message: dict[str, object] = {"role": "assistant"}
            if message.content is not None:
                assistant_message["content"] = message.content
            if calls:
                assistant_message["tool_calls"] = [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.function.name,
                            "arguments": call.function.arguments,
                        },
                    }
                    for call in calls
                ]
            messages.append(assistant_message)  # type: ignore[arg-type]

            if not calls:
                if message.content is None or not message.content.strip():
                    raise RuntimeError("The LLM returned an empty final response.")
                return message.content

            for call in calls:
                tool_calls_used += 1
                if progress_callback is not None:
                    progress_callback(f"Tool: {call.function.name}")
                if tool_calls_used > MAX_TOOL_CALLS:
                    result = "Tool error: the project tool-call limit was reached."
                else:
                    result = _dispatch_tool(
                        call.function.name,
                        call.function.arguments,
                        workspace,
                        approval_callback,
                    )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": result,
                    }
                )

        raise RuntimeError(
            f"Project generation stopped after {MAX_TOOL_ROUNDS} LLM rounds."
        )


def _dispatch_tool(
    name: str,
    raw_arguments: str,
    workspace: Workspace,
    approval_callback: Callable[[str], bool] | None,
) -> str:
    try:
        arguments = json.loads(raw_arguments)
    except JSONDecodeError as error:
        return f"Tool error: invalid JSON arguments: {error.msg}."
    if not isinstance(arguments, dict) or not all(
        isinstance(key, str) for key in arguments
    ):
        return "Tool error: arguments must be a JSON object."

    try:
        if name == "inspect_project":
            _require_keys(arguments, set())
            entries = workspace.inspect()
            return "\n".join(entries) if entries else "Workspace is empty."
        if name == "search_files":
            _require_keys(arguments, {"query"}, {"file_pattern"})
            query = _string_argument(arguments, "query")
            pattern = arguments.get("file_pattern", "*")
            if not isinstance(pattern, str):
                raise ValueError("file_pattern must be a string.")
            results = workspace.search(query, pattern)
            return "\n".join(results) if results else "No matching files or text."
        if name == "read_file":
            _require_keys(arguments, {"path"})
            return workspace.read(_string_argument(arguments, "path"))
        if name == "create_file":
            _require_keys(arguments, {"path", "content"})
            created = workspace.create(
                _string_argument(arguments, "path"),
                _string_argument(arguments, "content"),
            )
            return f"Created {created}."
        if name == "edit_file":
            _require_keys(arguments, {"path", "old_text", "new_text"})
            edited = workspace.replace_once(
                _string_argument(arguments, "path"),
                _string_argument(arguments, "old_text"),
                _string_argument(arguments, "new_text"),
            )
            return f"Edited {edited}."
        if name == "run_python_file":
            _require_keys(arguments, {"path"})
            result = run_python_file(
                workspace,
                _string_argument(arguments, "path"),
                approval_callback=approval_callback,
            )
            return _execution_result_json(result, workspace)
        if name == "run_tests":
            _require_keys(arguments, set())
            result = run_tests(
                workspace, approval_callback=approval_callback
            )
            return _execution_result_json(result, workspace)
    except (OSError, UnicodeError, TypeError, ValueError) as error:
        return f"Tool error: {error}"
    return f"Tool error: unknown tool {name!r}."


def _require_keys(
    arguments: dict[str, object],
    required: set[str],
    optional: set[str] | None = None,
) -> None:
    allowed = required | (optional or set())
    if not required.issubset(arguments) or not set(arguments).issubset(allowed):
        raise ValueError(
            f"Expected required arguments {sorted(required)} and optional "
            f"arguments {sorted(optional or set())}; received {sorted(arguments)}."
        )


def _string_argument(arguments: dict[str, object], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str):
        raise TypeError(f"{key} must be a string.")
    return value


def _execution_result_json(
    result: ExecutionResult, workspace: Workspace
) -> str:
    workspace_path = str(workspace.root)
    return json.dumps(
        {
            "status": result.status,
            "return_code": result.return_code,
            "stdout": result.stdout.replace(workspace_path, "[workspace]"),
            "stderr": result.stderr.replace(workspace_path, "[workspace]"),
            "detail": result.detail.replace(workspace_path, "[workspace]"),
        },
        ensure_ascii=False,
    )
