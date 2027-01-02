from enum import Enum
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProjectType(str, Enum):
    ECOMMERCE = "ecommerce"
    CRM = "crm"
    HOSPITAL = "hospital"
    UNIVERSITY = "university"
    BLOG = "blog"
    CUSTOM = "custom"


class OperatingMode(str, Enum):
    DEVELOPMENT = "development"
    DEMO = "demo"
    QA = "qa"
    STRESS = "stress"


class Language(str, Enum):
    ARABIC = "ar"
    ENGLISH = "en"
    MIXED = "mixed"


class VolumePreset(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    CUSTOM = "custom"


class ColumnModel(BaseModel):
    name: str
    data_type: str
    nullable: bool = True
    primary_key: bool = False
    auto_increment: bool = False
    unique: bool = False
    default: str | None = None
    max_length: int | None = None
    enum_values: list[str] | None = None


class ForeignKeyModel(BaseModel):
    column: str
    referenced_table: str
    referenced_column: str
    on_delete: str | None = None
    on_update: str | None = None


class TableModel(BaseModel):
    name: str
    columns: list[ColumnModel] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyModel] = Field(default_factory=list)
    indexes: list[str] = Field(default_factory=list)


class RelationshipType(str, Enum):
    ONE_TO_ONE = "one_to_one"
    ONE_TO_MANY = "one_to_many"
    MANY_TO_MANY = "many_to_many"
    SELF_REFERENCE = "self_reference"


class RelationshipModel(BaseModel):
    type: RelationshipType
    from_table: str
    from_column: str
    to_table: str
    to_column: str


class MySQLConnectionInfo(BaseModel):
    host: str
    port: int = 3306
    database: str
    username: str
    password: str


class SchemaModel(BaseModel):
    tables: list[TableModel] = Field(default_factory=list)
    relationships: list[RelationshipModel] = Field(default_factory=list)
    dependency_order: list[str] = Field(default_factory=list)


class SchemaVersion(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    version_number: int
    description: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    schema_snapshot: SchemaModel = Field(alias="schema")


class SchemaProposal(BaseModel):
    operation: Literal["add_index"]
    table: str
    column: str


class SchemaFinding(BaseModel):
    id: str
    title: str
    category: str
    severity: Literal["info", "low", "medium", "high"]
    affected_table: str | None = None
    affected_column: str | None = None
    description: str
    impact: str
    recommendation: str
    proposal: SchemaProposal | None = None


class SchemaAgentReport(BaseModel):
    mode: Literal["generative", "rule-based"]
    findings: list[SchemaFinding] = Field(default_factory=list)


class SchemaAnalysisReport(BaseModel):
    table_count: int = 0
    column_count: int = 0
    foreign_key_count: int = 0
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class VolumeConfig(BaseModel):
    preset: VolumePreset = VolumePreset.MEDIUM
    counts: dict[str, int] = Field(default_factory=dict)


class DomainEntity(BaseModel):
    name: str
    mapped_tables: list[str] = Field(default_factory=list)
    description: str | None = None


class DomainUnderstanding(BaseModel):
    domain: str
    summary: str
    entities: list[DomainEntity] = Field(default_factory=list)
    scenarios: list[str] = Field(default_factory=list)


class GenerationStep(BaseModel):
    order: int
    table: str
    description: str
    estimated_rows: int = 0


class GenerationPlan(BaseModel):
    steps: list[GenerationStep] = Field(default_factory=list)
    total_estimated_rows: int = 0


class TableProgress(BaseModel):
    table: str
    status: str = "pending"
    rows_generated: int = 0
    progress_percent: float = 0.0


class ValidationIssue(BaseModel):
    table: str
    column: str | None = None
    issue_type: str
    message: str
    count: int = 1


class ValidationResult(BaseModel):
    passed: bool = True
    issues: list[ValidationIssue] = Field(default_factory=list)


class ExecutionReport(BaseModel):
    success: bool = False
    tables_count: int = 0
    rows_generated: int = 0
    execution_time_seconds: float = 0.0
    warnings: int = 0
    errors: int = 0
    table_breakdown: dict[str, int] = Field(default_factory=dict)


class GenerationRunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class GenerationRun(BaseModel):
    id: str
    status: GenerationRunStatus = GenerationRunStatus.PENDING
    progress: list[TableProgress] = Field(default_factory=list)
    validation: ValidationResult | None = None
    report: ExecutionReport | None = None


class ClassificationResult(BaseModel):
    domain: str
    confidence: float
    entities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    suggested_data_types: dict[str, str] = Field(default_factory=dict)
    explanation: str = ""


class Project(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    owner_id: str | None = None
    name: str
    description: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    dbms_type: str | None = None
    project_type: ProjectType = ProjectType.CUSTOM
    mode: OperatingMode = OperatingMode.DEVELOPMENT
    language: Language = Language.ENGLISH
    db_schema: SchemaModel | None = Field(default=None, serialization_alias="schema")
    schema_versions: list[SchemaVersion] = Field(default_factory=list)
    current_schema_version_id: str | None = None
    db_connection: MySQLConnectionInfo | None = None
    analysis: SchemaAnalysisReport | None = None
    domain: DomainUnderstanding | None = None
    volume: VolumeConfig | None = None
    plan: GenerationPlan | None = None
    current_run: GenerationRun | None = None
    generated_data: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
