import uuid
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
        self._projects[project.id] = project
        return project

    def list_all(self) -> list[Project]:
        return list(self._projects.values())

    def delete(self, project_id: str) -> bool:
        return self._projects.pop(project_id, None) is not None


store = ProjectStore()
