import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from software_factory.models import Project, Run, RunStatus


class SQLiteStore:
    """Persist Factory projects and workflow runs in a local SQLite database."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path.resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    workspace_path TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(project_id),
                    goal TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS runs_created_at_idx
                    ON runs(created_at DESC);
                """
            )

    def create_run(self, project: Project, run: Run) -> None:
        if run.project_id != project.project_id:
            raise ValueError("Run project_id must match the supplied project.")

        with self._connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute(
                """
                INSERT INTO projects (project_id, name, workspace_path, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    project.project_id,
                    project.name,
                    project.workspace_path,
                    project.created_at.isoformat(),
                ),
            )
            connection.execute(
                """
                INSERT INTO runs (run_id, project_id, goal, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.project_id,
                    run.goal,
                    run.status.value,
                    run.created_at.isoformat(),
                ),
            )

    def list_recent_runs(self, limit: int = 10) -> list[Run]:
        if limit < 1:
            raise ValueError("limit must be a positive integer.")

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT run_id, project_id, goal, status, created_at
                FROM runs
                ORDER BY created_at DESC, run_id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            Run(
                run_id=row["run_id"],
                project_id=row["project_id"],
                goal=row["goal"],
                status=RunStatus(row["status"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def update_run_status(self, run_id: str, status: RunStatus) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE runs SET status = ? WHERE run_id = ?",
                (status.value, run_id),
            )
        if cursor.rowcount != 1:
            raise LookupError(f"No run exists with ID {run_id!r}.")


def utc_now() -> datetime:
    return datetime.now(UTC)
