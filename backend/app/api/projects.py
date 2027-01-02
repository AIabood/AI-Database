import time
import uuid

import pymysql
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File

from app.ai.agent import AIAgent
from app.config import settings
from app.export.exporter import execute_insert, export_csv, export_json, export_sql
from app.generation.engine import generate_all
from app.models.domain import (
    ExecutionReport,
    GenerationRun,
    GenerationRunStatus,
    MySQLConnectionInfo,
    Project,
    SchemaVersion,
    TableProgress,
    VolumeConfig,
)
from app.models.requests import (
    ClassifyRequest,
    AnalyzeSchemaRequest,
    CreateSchemaVersionRequest,
    CreateProjectRequest,
    ExportRequest,
    MySQLConnectionRequest,
    ParseSchemaRequest,
    VolumeConfigRequest,
)
from app.schema.introspector import introspect_mysql
from app.schema.parser import (
    analyze_schema,
    build_dependency_order,
    detect_relationships,
    parse_sql_schema,
)
from app.store import store
from app.validation.validator import validate_generated_data
from app.api.auth import get_current_user
from app.auth.models import User


def require_project_owner(
    request: Request,
    user: User = Depends(get_current_user),
) -> None:
    project_id = request.path_params.get("project_id")
    if project_id and not store.is_owned_by(project_id, user.id):
        raise HTTPException(status_code=404, detail="Project not found")

router = APIRouter(
    prefix="/api/projects",
    tags=["projects"],
    dependencies=[Depends(require_project_owner)],
)


@router.post("/classify")
def classify_api(body: ClassifyRequest):
    from app.classification.classifier import classify_description

    return classify_description(body.description)


@router.post("")
def create_project(body: CreateProjectRequest, user: User = Depends(get_current_user)):
    project = store.create(
        name=body.name,
        description=body.description,
        project_type=body.project_type,
        owner_id=user.id,
    )
    return {"id": project.id, "name": project.name, "description": project.description}


@router.get("")
def list_projects(user: User = Depends(get_current_user)):
    return [
        {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "type": project.project_type.value,
            "dbms_type": project.dbms_type,
            "table_count": len(project.db_schema.tables) if project.db_schema else None,
            "has_ai_analysis": project.domain is not None,
            "created_at": project.created_at.isoformat(),
            "updated_at": project.updated_at.isoformat(),
        }
        for project in store.list_all(user.id)
    ]


@router.get("/{project_id}")
def get_project(project_id: str):
    project = _get_project(project_id)
    details = project.model_dump(
        exclude={"generated_data", "db_connection", "schema_versions"}
    )
    details["current_schema_version"] = next(
        (
            version.version_number
            for version in project.schema_versions
            if version.id == project.current_schema_version_id
        ),
        None,
    )
    return details


@router.post("/{project_id}/schema/upload")
async def upload_schema(project_id: str, file: UploadFile = File(...)):
    project = _get_project(project_id)
    content = (await file.read()).decode("utf-8", errors="replace")
    try:
        project.db_schema = parse_sql_schema(content)
        project.analysis = analyze_schema(project.db_schema)
        project.dbms_type = "mysql"
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    version = _record_schema_version(project, "Imported SQL schema")
    return {"schema": project.db_schema, "analysis": project.analysis, "version": version}


@router.post("/{project_id}/schema/connect")
def connect_schema(project_id: str, body: MySQLConnectionRequest):
    project = _get_project(project_id)
    try:
        project.db_schema = introspect_mysql(
            body.host, body.port, body.database, body.username, body.password
        )
        project.analysis = analyze_schema(project.db_schema)
        project.dbms_type = "mysql"
        project.db_connection = MySQLConnectionInfo(
            host=body.host,
            port=body.port,
            database=body.database,
            username=body.username,
            password=body.password,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Connection failed: {exc}") from exc
    version = _record_schema_version(project, "Imported database schema")
    return {"schema": project.db_schema, "analysis": project.analysis, "version": version}


@router.post("/{project_id}/schema/parse")
def parse_schema(project_id: str, body: ParseSchemaRequest):
    _get_project(project_id)
    try:
        schema = parse_sql_schema(body.sql, body.dialect)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"schema": schema, "analysis": analyze_schema(schema, body.dialect)}


@router.get("/{project_id}/schema/versions")
def list_schema_versions(project_id: str):
    project = _get_project(project_id)
    return {
        "current_version_id": project.current_schema_version_id,
        "versions": [
            version.model_dump(exclude={"schema_snapshot"})
            for version in reversed(project.schema_versions)
        ],
    }


@router.get("/{project_id}/schema/versions/{version_id}")
def get_schema_version(project_id: str, version_id: str):
    project = _get_project(project_id)
    version = next((item for item in project.schema_versions if item.id == version_id), None)
    if version is None:
        raise HTTPException(status_code=404, detail="Schema version not found")
    return version


@router.post("/{project_id}/schema/versions/{version_id}/restore")
def restore_schema_version(project_id: str, version_id: str):
    project = _get_project(project_id)
    version = next((item for item in project.schema_versions if item.id == version_id), None)
    if version is None:
        raise HTTPException(status_code=404, detail="Schema version not found")
    return {
        "schema": version.schema_snapshot.model_copy(deep=True),
        "source_version": version.version_number,
        "requires_save": True,
    }


@router.post("/{project_id}/schema/versions")
def create_schema_version(project_id: str, body: CreateSchemaVersionRequest):
    project = _get_project(project_id)
    candidate_schema = body.schema_snapshot.model_copy(deep=True)
    candidate_schema.relationships = detect_relationships(candidate_schema)
    candidate_schema.dependency_order = build_dependency_order(candidate_schema)
    validation = analyze_schema(candidate_schema, body.dialect)
    if validation.errors:
        raise HTTPException(
            status_code=400,
            detail={"message": "Schema contains validation errors", "errors": validation.errors},
        )
    project.db_schema = candidate_schema
    project.dbms_type = body.dialect
    project.analysis = validation
    version = _record_schema_version(project, body.description)
    return {
        "version": version,
        "analysis": project.analysis,
    }


@router.post("/{project_id}/schema/analyze")
def analyze(project_id: str):
    project = _get_project(project_id)
    if not project.db_schema:
        raise HTTPException(status_code=400, detail="No schema imported")
    project.analysis = analyze_schema(project.db_schema, project.dbms_type or "mysql")
    store.update(project)
    return project.analysis


@router.post("/{project_id}/ai/understand")
def ai_understand(project_id: str):
    project = _get_project(project_id)
    if not project.db_schema:
        raise HTTPException(status_code=400, detail="No schema imported")
    agent = AIAgent()
    project.domain = agent.understand_domain(project)
    store.update(project)
    return project.domain


@router.post("/{project_id}/ai/analyze")
def analyze_schema_with_agent(project_id: str, body: AnalyzeSchemaRequest):
    project = _get_project(project_id)
    analysis_project = project.model_copy(update={"db_schema": body.schema_snapshot})
    try:
        return AIAgent().analyze_schema(analysis_project)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="The AI provider returned an invalid analysis") from exc


@router.post("/{project_id}/plan")
def build_plan(project_id: str, body: VolumeConfigRequest):
    project = _get_project(project_id)
    if not project.db_schema:
        raise HTTPException(status_code=400, detail="No schema imported")
    project.volume = VolumeConfig(preset=body.preset, counts=body.counts)
    project.language = body.language
    project.mode = body.mode
    agent = AIAgent()
    project.plan = agent.build_plan(project)
    store.update(project)
    return project.plan


@router.post("/{project_id}/generate")
def start_generation(project_id: str):
    project = _get_project(project_id)
    if not project.plan:
        raise HTTPException(status_code=400, detail="No generation plan")

    run_id = str(uuid.uuid4())
    start = time.time()

    project.current_run = GenerationRun(
        id=run_id,
        status=GenerationRunStatus.RUNNING,
        progress=[
            TableProgress(table=s.table, status="pending")
            for s in project.plan.steps
        ],
    )
    store.update(project)

    progress = []
    for step in project.plan.steps:
        tp = TableProgress(table=step.table, status="running")
        progress.append(tp)

    project.generated_data = generate_all(project)

    for tp in progress:
        tp.status = "completed"
        tp.rows_generated = len(project.generated_data.get(tp.table, []))
        tp.progress_percent = 100.0

    validation = validate_generated_data(project)
    elapsed = time.time() - start
    total_rows = sum(len(rows) for rows in project.generated_data.values())

    report = ExecutionReport(
        success=validation.passed,
        tables_count=len(project.generated_data),
        rows_generated=total_rows,
        execution_time_seconds=round(elapsed, 2),
        warnings=len(validation.issues),
        errors=0 if validation.passed else len(validation.issues),
        table_breakdown={t: len(r) for t, r in project.generated_data.items()},
    )

    project.current_run = GenerationRun(
        id=run_id,
        status=GenerationRunStatus.COMPLETED,
        progress=progress,
        validation=validation,
        report=report,
    )
    store.update(project)

    return {
        "run_id": run_id,
        "status": "completed",
        "progress": progress,
        "validation": validation,
        "report": report,
    }


@router.get("/{project_id}/generate/status")
def generation_status(project_id: str):
    project = _get_project(project_id)
    if not project.current_run:
        raise HTTPException(status_code=404, detail="No generation run found")
    return project.current_run


@router.post("/{project_id}/validate")
def validate(project_id: str):
    project = _get_project(project_id)
    result = validate_generated_data(project)
    return result


@router.post("/{project_id}/export")
def export_data(project_id: str, body: ExportRequest):
    project = _get_project(project_id)
    if not project.generated_data:
        raise HTTPException(status_code=400, detail="No generated data")

    if body.format == "sql":
        return {"format": "sql", "content": export_sql(project)}
    if body.format == "json":
        return {"format": "json", "content": export_json(project)}
    if body.format == "csv":
        return {"format": "csv", "files": export_csv(project)}
    if body.format == "insert":
        connection = body.connection or project.db_connection
        if connection is None:
            connection = MySQLConnectionInfo(
                host=settings.mysql_host if hasattr(settings, "mysql_host") else "localhost",
                port=getattr(settings, "mysql_port", 3306),
                database=settings.mysql_database if hasattr(settings, "mysql_database") else "",
                username=settings.mysql_username if hasattr(settings, "mysql_username") else "",
                password=settings.mysql_password if hasattr(settings, "mysql_password") else "",
            )

        if isinstance(connection, MySQLConnectionInfo):
            effective_connection = connection
        else:
            effective_connection = MySQLConnectionInfo(
                host=getattr(connection, "host", "") or "",
                port=getattr(connection, "port", 3306) or 3306,
                database=getattr(connection, "database", "") or "",
                username=getattr(connection, "username", "") or "",
                password=getattr(connection, "password", "") or "",
            )

        if not effective_connection.host or not effective_connection.database or not effective_connection.username:
            if project.db_connection:
                effective_connection = project.db_connection
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Connection required for direct insert. Provide MySQL credentials or connect a database first.",
                )

        if not effective_connection.host or not effective_connection.database or not effective_connection.username:
            raise HTTPException(
                status_code=400,
                detail="Connection required for direct insert. Provide MySQL credentials or connect a database first.",
            )
        try:
            count = execute_insert(
                project,
                effective_connection.host,
                effective_connection.port,
                effective_connection.database,
                effective_connection.username,
                effective_connection.password,
            )
        except pymysql.err.DataError as exc:
            raise HTTPException(status_code=400, detail=f"Insert failed: {exc}") from exc
        except pymysql.err.OperationalError as exc:
            raise HTTPException(status_code=400, detail=f"Insert failed: {exc}") from exc
        return {"format": "insert", "rows_inserted": count}

    raise HTTPException(status_code=400, detail=f"Unknown format: {body.format}")


@router.get("/{project_id}/report")
def get_report(project_id: str):
    project = _get_project(project_id)
    if not project.current_run or not project.current_run.report:
        raise HTTPException(status_code=404, detail="No report available")
    return project.current_run.report


def _get_project(project_id: str):
    project = store.get(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _record_schema_version(project: Project, description: str | None) -> SchemaVersion:
    if project.db_schema is None:
        raise ValueError("Cannot save a schema version without a schema")
    version = SchemaVersion(
        id=str(uuid.uuid4()),
        version_number=len(project.schema_versions) + 1,
        description=description,
        schema_snapshot=project.db_schema.model_copy(deep=True),
    )
    project.schema_versions.append(version)
    project.current_schema_version_id = version.id
    store.update(project)
    return version


def classify_api(body: ClassifyRequest):
    from app.classification.classifier import classify_description

    return classify_description(body.description)
