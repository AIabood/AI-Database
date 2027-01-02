import uuid
from datetime import datetime, timezone
from typing import Any

from app.models.domain import Project


class ProjectStore:
    """In-memory project store for MVP."""

    def __init__(self) -> None:
        self._projects: dict[str, Project] = {}

    def create(self, **kwargs: Any) -> Project:
        project_id = str(uuid.uuid4())
        project = Project(id=project_id, **kwargs)
        self._projects[project_id] = project
        return project

    def get(self, project_id: str) -> Project | None:
        return self._projects.get(project_id)

    def update(self, project: Project) -> Project:
        project.updated_at = datetime.now(timezone.utc)
        self._projects[project.id] = project
        return project

    def list_all(self, owner_id: str | None = None) -> list[Project]:
        projects = self._projects.values()
        if owner_id is not None:
            projects = (project for project in projects if project.owner_id == owner_id)
        return sorted(projects, key=lambda project: project.updated_at, reverse=True)

    def is_owned_by(self, project_id: str, owner_id: str) -> bool:
        project = self._projects.get(project_id)
        return project is not None and project.owner_id == owner_id

    def delete(self, project_id: str) -> bool:
        return self._projects.pop(project_id, None) is not None


store = ProjectStore()
