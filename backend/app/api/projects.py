import time
import uuid

import pymysql
from fastapi import APIRouter, HTTPException, UploadFile, File

from app.ai.agent import AIAgent
from app.config import settings
from app.export.exporter import execute_insert, export_csv, export_json, export_sql
from app.generation.engine import generate_all
from app.models.domain import (
    ExecutionReport,
    GenerationRun,
    GenerationRunStatus,
    MySQLConnectionInfo,
    TableProgress,
    VolumeConfig,
)
from app.models.requests import (
    ClassifyRequest,
    CreateProjectRequest,
    ExportRequest,
    MySQLConnectionRequest,
    VolumeConfigRequest,
)
from app.schema.introspector import introspect_mysql
from app.schema.parser import analyze_schema, parse_sql_schema
from app.store import store
from app.validation.validator import validate_generated_data

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("/classify")
def classify_api(body: ClassifyRequest):
    from app.classification.classifier import classify_description

    return classify_description(body.description)


@router.post("")
def create_project(body: CreateProjectRequest):
    project = store.create(
        name=body.name,
        description=body.description,
        project_type=body.project_type,
    )
    return {"id": project.id, "name": project.name, "description": project.description}


@router.get("")
def list_projects():
    return [
        {"id": p.id, "name": p.name, "description": p.description, "type": p.project_type}
        for p in store.list_all()
    ]


@router.get("/{project_id}")
def get_project(project_id: str):
    project = _get_project(project_id)
    return project.model_dump(exclude={"generated_data"})


@router.post("/{project_id}/schema/upload")
async def upload_schema(project_id: str, file: UploadFile = File(...)):
    project = _get_project(project_id)
    content = (await file.read()).decode("utf-8", errors="replace")
    try:
        project.db_schema = parse_sql_schema(content)
        project.analysis = analyze_schema(project.db_schema)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    store.update(project)
    return {"schema": project.db_schema, "analysis": project.analysis}


@router.post("/{project_id}/schema/connect")
def connect_schema(project_id: str, body: MySQLConnectionRequest):
    project = _get_project(project_id)
    try:
        project.db_schema = introspect_mysql(
            body.host, body.port, body.database, body.username, body.password
        )
        project.analysis = analyze_schema(project.db_schema)
        project.db_connection = MySQLConnectionInfo(
            host=body.host,
            port=body.port,
            database=body.database,
            username=body.username,
            password=body.password,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Connection failed: {exc}") from exc
    store.update(project)
    return {"schema": project.db_schema, "analysis": project.analysis}


@router.post("/{project_id}/schema/analyze")
def analyze(project_id: str):
    project = _get_project(project_id)
    if not project.db_schema:
        raise HTTPException(status_code=400, detail="No schema imported")
    project.analysis = analyze_schema(project.db_schema)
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


def classify_api(body: ClassifyRequest):
    from app.classification.classifier import classify_description

    return classify_description(body.description)
