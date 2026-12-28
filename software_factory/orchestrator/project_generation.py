from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from software_factory.agents.project_builder import ProjectBuilder
from software_factory.evaluator import Evaluation, evaluate_project
from software_factory.llm import OpenAICompatibleClient
from software_factory.tools.filesystem import Workspace

MAX_REPAIR_PASSES = 1


@dataclass(frozen=True)
class GenerationResult:
    files: list[str]
    builder_report: str
    evaluation: Evaluation | None
    evaluation_error: str | None


class ProjectGenerator:
    """Generate, inventory, and boundedly evaluate one workspace."""

    def __init__(self, llm: OpenAICompatibleClient) -> None:
        self.llm = llm
        self.builder = ProjectBuilder(llm)

    def generate(
        self,
        task: str,
        workspace_path: Path | str,
        *,
        approval_callback: Callable[[str], bool] | None = None,
        progress_callback: Callable[[str], None] | None = None,
    ) -> GenerationResult:
        workspace = Workspace(workspace_path)
        _announce(progress_callback, "Generating project files")
        report = self.builder.run(
            task,
            workspace,
            approval_callback=approval_callback,
            progress_callback=progress_callback,
        )
        files = workspace.inspect()
        if not files:
            raise RuntimeError("The builder completed without creating project files.")

        evaluation: Evaluation | None = None
        evaluation_error: str | None = None
        for repair_pass in range(MAX_REPAIR_PASSES + 1):
            _announce(progress_callback, "Evaluating generated project")
            try:
                evaluation = evaluate_project(self.llm, task, files, report)
                evaluation_error = None
            except RuntimeError as error:
                evaluation = None
                evaluation_error = str(error)
                break

            if evaluation.verdict == "complete":
                break
            if repair_pass == MAX_REPAIR_PASSES or not evaluation.guidance.strip():
                break

            _announce(progress_callback, "Repairing evaluated gaps")
            report = self.builder.run(
                task,
                workspace,
                approval_callback=approval_callback,
                progress_callback=progress_callback,
                additional_context=evaluation.guidance,
            )
            files = workspace.inspect()

        return GenerationResult(
            files=files,
            builder_report=report,
            evaluation=evaluation,
            evaluation_error=evaluation_error,
        )


def _announce(
    callback: Callable[[str], None] | None, stage: str
) -> None:
    if callback is not None:
        callback(stage)
