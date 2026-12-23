from pydantic import BaseModel, Field

from app.models.domain import (
    Language,
    OperatingMode,
    ProjectType,
    VolumeConfig,
    VolumePreset,
)


class CreateProjectRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    project_type: ProjectType = ProjectType.CUSTOM


class MySQLConnectionRequest(BaseModel):
    host: str
    port: int = 3306
    database: str
    username: str
    password: str


class VolumeConfigRequest(BaseModel):
    preset: VolumePreset = VolumePreset.MEDIUM
    counts: dict[str, int] = Field(default_factory=dict)
    language: Language = Language.ENGLISH
    mode: OperatingMode = OperatingMode.DEVELOPMENT


class ClassifyRequest(BaseModel):
    description: str = Field(..., min_length=1, max_length=4000)


class ExportFormat(str):
    SQL = "sql"
    CSV = "csv"
    JSON = "json"
    INSERT = "insert"


class ExportRequest(BaseModel):
    format: str = "sql"
    connection: MySQLConnectionRequest | None = None
