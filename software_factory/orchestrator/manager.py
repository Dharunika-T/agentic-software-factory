import re
import uuid
from pathlib import Path

from software_factory.models import Project, Run, RunStatus
from software_factory.storage.sqlite_store import SQLiteStore, utc_now


class FactoryManager:
    """Own initial run creation and retrieval for the CLI foundation."""

    def __init__(self, store: SQLiteStore, projects_directory: Path) -> None:
        self.store = store
        self.projects_directory = projects_directory.resolve()

    def submit_request(self, goal: str) -> tuple[Project, Run]:
        normalized_goal = goal.strip()
        if not normalized_goal:
            raise ValueError("A project request cannot be empty.")

        run_id = str(uuid.uuid4())
        project_id = str(uuid.uuid4())
        name = _project_name(normalized_goal)
        workspace_path = self.projects_directory / (
            f"{_project_slug(name)}-{run_id[:8]}"
        )
        created_at = utc_now()

        project = Project(
            project_id=project_id,
            name=name,
            workspace_path=str(workspace_path),
            created_at=created_at,
        )
        run = Run(
            run_id=run_id,
            project_id=project_id,
            goal=normalized_goal,
            status=RunStatus.CREATED,
            created_at=created_at,
        )
        self.projects_directory.mkdir(parents=True, exist_ok=True)
        Path(project.workspace_path).mkdir()
        self.store.create_run(project, run)
        return project, run

    def recent_runs(self, limit: int = 10) -> list[Run]:
        return self.store.list_recent_runs(limit)

    def update_run_status(self, run_id: str, status: RunStatus) -> None:
        self.store.update_run_status(run_id, status)


def _project_name(goal: str) -> str:
    name = re.sub(r"^\s*build\s+", "", goal, count=1, flags=re.IGNORECASE)
    name = re.split(r"\s+using\s+", name, maxsplit=1, flags=re.IGNORECASE)[0]
    return name.strip()[:100] or "New Project"


def _project_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return slug or "project"
