import argparse
import sys
from pathlib import Path
from typing import TextIO

from software_factory.config import LLMConfig
from software_factory.llm import OpenAICompatibleClient
from software_factory.models import RunStatus
from software_factory.orchestrator.manager import FactoryManager
from software_factory.orchestrator.project_generation import ProjectGenerator
from software_factory.storage.sqlite_store import SQLiteStore

APP_DIRECTORY = Path(__file__).resolve().parents[2]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate software projects from natural-language requests."
    )
    parser.add_argument(
        "--request",
        help="submit one project request and exit",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=APP_DIRECTORY / "data",
        help="directory for local Factory state (default: ./data)",
    )
    parser.add_argument(
        "--projects-dir",
        type=Path,
        default=APP_DIRECTORY / "projects",
        help="directory reserved for generated projects (default: ./projects)",
    )
    parser.add_argument(
        "--record-only",
        action="store_true",
        help="save requests without calling an LLM or generating files",
    )
    return parser


def _show_help(output: TextIO) -> None:
    print(
        "Enter a project request to create a run record.\n"
        "Commands: /help, /status, /quit",
        file=output,
    )


def _show_status(manager: FactoryManager, output: TextIO) -> None:
    runs = manager.recent_runs()
    if not runs:
        print("No project runs yet.", file=output)
        return

    print("Recent runs:", file=output)
    for run in runs:
        print(
            f"- {run.run_id[:8]}  {run.status.value:<18}  {run.goal}",
            file=output,
        )


def _submit_request(
    manager: FactoryManager,
    goal: str,
    output: TextIO,
    input_stream: TextIO,
    generator: ProjectGenerator | None,
) -> None:
    project, run = manager.submit_request(goal)
    print("Request recorded.", file=output)
    print(f"Run ID: {run.run_id}", file=output)
    print(f"Project: {project.name}", file=output)
    print(f"Reserved workspace: {project.workspace_path}", file=output)
    if generator is None:
        print("Status: created (record-only mode).", file=output)
        return

    manager.update_run_status(run.run_id, RunStatus.IN_PROGRESS)
    print("Status: in_progress.", file=output)

    def approve_execution(description: str) -> bool:
        print(f"\nApproval required.\n{description}", file=output)
        print("Allow this command? [y/N]: ", end="", file=output, flush=True)
        answer = input_stream.readline()
        return answer.strip().casefold() == "y"

    try:
        result = generator.generate(
            run.goal,
            project.workspace_path,
            approval_callback=approve_execution,
            progress_callback=lambda stage: print(f"\n[{stage}]", file=output),
        )
    except (OSError, RuntimeError, ValueError) as error:
        manager.update_run_status(run.run_id, RunStatus.FAILED)
        print(f"Generation failed: {error}", file=output)
        print(f"Partial output, if any, remains at {project.workspace_path}", file=output)
        return

    status = (
        RunStatus.COMPLETED
        if result.evaluation is not None
        and result.evaluation.verdict == "complete"
        else RunStatus.BLOCKED
    )
    manager.update_run_status(run.run_id, status)
    print(f"\nStatus: {status.value}.", file=output)
    print(f"Generated files: {len(result.files)}", file=output)
    for path in result.files[:30]:
        print(f"  {path}", file=output)
    if len(result.files) > 30:
        print(f"  ... {len(result.files) - 30} more", file=output)
    if result.evaluation is not None:
        print(
            f"Review: {result.evaluation.verdict} — {result.evaluation.reason}",
            file=output,
        )
    if result.evaluation_error is not None:
        print(f"Review unavailable: {result.evaluation_error}", file=output)
    print(
        "Review checks the report and file inventory; it does not prove the "
        "generated code runs.",
        file=output,
    )


def run_cli(
    manager: FactoryManager,
    input_stream: TextIO = sys.stdin,
    output_stream: TextIO = sys.stdout,
    request: str | None = None,
    generator: ProjectGenerator | None = None,
) -> None:
    if request is not None:
        _submit_request(manager, request, output_stream, input_stream, generator)
        return

    print("Welcome to Agentic Software Factory", file=output_stream)
    _show_help(output_stream)
    while True:
        print("\n> ", end="", file=output_stream, flush=True)
        line = input_stream.readline()
        if not line:
            print("\nGoodbye.", file=output_stream)
            return

        entry = line.strip()
        if not entry:
            continue
        command = entry.casefold()
        if command in {"/quit", "exit"}:
            print("Goodbye.", file=output_stream)
            return
        if command == "/help":
            _show_help(output_stream)
        elif command == "/status":
            _show_status(manager, output_stream)
        elif command.startswith("/"):
            print(f"Unknown command: {entry}. Use /help.", file=output_stream)
        else:
            _submit_request(
                manager, entry, output_stream, input_stream, generator
            )


def main(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    if args.record_only:
        store = SQLiteStore(args.data_dir / "factory.sqlite3")
        manager = FactoryManager(store, args.projects_dir)
        run_cli(manager, request=args.request)
        return

    try:
        config = LLMConfig.from_environment()
    except (RuntimeError, ValueError) as error:
        print(f"LLM configuration error: {error}", file=sys.stderr)
        raise SystemExit(2) from error
    client = OpenAICompatibleClient(config)
    try:
        store = SQLiteStore(args.data_dir / "factory.sqlite3")
        manager = FactoryManager(store, args.projects_dir)
        run_cli(
            manager,
            request=args.request,
            generator=ProjectGenerator(client),
        )
    finally:
        client.close()


if __name__ == "__main__":
    main()
