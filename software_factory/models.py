from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class RunStatus(StrEnum):
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    AWAITING_APPROVAL = "awaiting_approval"
    BLOCKED = "blocked"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Project:
    project_id: str
    name: str
    workspace_path: str
    created_at: datetime


@dataclass(frozen=True)
class Run:
    run_id: str
    project_id: str
    goal: str
    status: RunStatus
    created_at: datetime

