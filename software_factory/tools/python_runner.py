import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from software_factory.tools.filesystem import Workspace

EXECUTION_TIMEOUT_SECONDS = 60
MAX_OUTPUT_CHARACTERS = 12_000
ApprovalCallback = Callable[[str], bool]


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    command: tuple[str, ...]
    return_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    detail: str = ""


def run_python_file(
    workspace: Workspace,
    relative_path: str,
    *,
    approval_callback: ApprovalCallback | None,
) -> ExecutionResult:
    try:
        script = workspace._resolve(relative_path)
    except ValueError as error:
        return ExecutionResult("rejected", (), detail=str(error))
    if not script.is_file() or script.suffix.casefold() != ".py":
        return ExecutionResult(
            "rejected",
            (),
            detail="Path must be an existing Python file in the workspace.",
        )

    relative_script = script.relative_to(workspace.root)
    command = (sys.executable, str(relative_script))
    return _run_approved(
        workspace.root,
        command,
        approval_callback,
        (
            "Python execution is not sandboxed. Approved code runs with your "
            f"operating-system permissions. Run {relative_script.as_posix()}?"
        ),
    )


def run_tests(
    workspace: Workspace,
    *,
    approval_callback: ApprovalCallback | None,
) -> ExecutionResult:
    command = (sys.executable, "-m", "pytest", "-q")
    return _run_approved(
        workspace.root,
        command,
        approval_callback,
        (
            "Python execution is not sandboxed. Project tests may run arbitrary "
            "code with your operating-system permissions. Run pytest?"
        ),
    )


def _run_approved(
    working_directory: Path,
    command: Sequence[str],
    approval_callback: ApprovalCallback | None,
    description: str,
) -> ExecutionResult:
    normalized_command = tuple(command)
    display_command = subprocess.list2cmdline(list(normalized_command))
    if approval_callback is None:
        return ExecutionResult(
            "denied",
            normalized_command,
            detail=(
                "Execution denied: no approval callback is configured. "
                f"Proposed command: {display_command}"
            ),
        )
    approval_text = (
        f"{description}\nCommand: {display_command}\n"
        f"Working directory: {working_directory}"
    )
    if not approval_callback(approval_text):
        return ExecutionResult(
            "cancelled",
            normalized_command,
            detail="Execution cancelled by user.",
        )

    try:
        completed = subprocess.run(
            list(normalized_command),
            cwd=working_directory,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=EXECUTION_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        return ExecutionResult(
            "timed_out",
            normalized_command,
            stdout=_limited_output(error.stdout),
            stderr=_limited_output(error.stderr),
            detail=f"Execution timed out after {EXECUTION_TIMEOUT_SECONDS} seconds.",
        )
    except OSError as error:
        return ExecutionResult(
            "error",
            normalized_command,
            detail=f"Could not start command: {error}",
        )

    return ExecutionResult(
        status="succeeded" if completed.returncode == 0 else "failed",
        command=normalized_command,
        return_code=completed.returncode,
        stdout=_limited_output(completed.stdout),
        stderr=_limited_output(completed.stderr),
    )


def _limited_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if len(value) <= MAX_OUTPUT_CHARACTERS:
        return value
    return value[:MAX_OUTPUT_CHARACTERS] + "\n[Output truncated.]"
