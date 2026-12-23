import pymysql
import pytest
from fastapi import HTTPException

from app.api import projects
from app.models.domain import MySQLConnectionInfo, Project
from app.models.requests import ExportRequest, MySQLConnectionRequest


def test_direct_insert_uses_project_connection_when_body_has_no_connection(monkeypatch):
    project = Project(
        id="proj-1",
        name="Demo",
        description="Demo project",
        generated_data={"users": [{"id": 1, "email": "a@example.com"}]},
        db_connection=MySQLConnectionInfo(
            host="db.example.com",
            port=3306,
            database="demo_db",
            username="demo_user",
            password="demo_pass",
        ),
    )

    monkeypatch.setattr(projects.store, "get", lambda _project_id: project)

    captured = {}

    def fake_execute_insert(project_obj, host, port, database, username, password):
        captured["project_obj"] = project_obj
        captured["host"] = host
        captured["port"] = port
        captured["database"] = database
        captured["username"] = username
        captured["password"] = password
        return 1

    monkeypatch.setattr(projects, "execute_insert", fake_execute_insert)

    response = projects.export_data("proj-1", ExportRequest(format="insert"))

    assert response["rows_inserted"] == 1
    assert captured["host"] == "db.example.com"
    assert captured["database"] == "demo_db"
    assert captured["username"] == "demo_user"
    assert captured["password"] == "demo_pass"


def test_direct_insert_returns_bad_request_on_mysql_error(monkeypatch):
    project = Project(
        id="proj-2",
        name="Demo",
        description="Demo project",
        generated_data={"users": [{"id": 1, "email": "a@example.com"}]},
        db_connection=MySQLConnectionInfo(
            host="db.example.com",
            port=3306,
            database="demo_db",
            username="demo_user",
            password="demo_pass",
        ),
    )

    monkeypatch.setattr(projects.store, "get", lambda _project_id: project)

    def fake_execute_insert(*_args, **_kwargs):
        raise pymysql.err.OperationalError(1045, "Access denied for user")

    monkeypatch.setattr(projects, "execute_insert", fake_execute_insert)

    with pytest.raises(HTTPException) as exc:
        projects.export_data("proj-2", ExportRequest(format="insert"))

    assert exc.value.status_code == 400
    assert "Insert failed" in exc.value.detail


def test_direct_insert_falls_back_to_project_connection_when_body_connection_is_incomplete(monkeypatch):
    project = Project(
        id="proj-3",
        name="Demo",
        description="Demo project",
        generated_data={"users": [{"id": 1, "email": "a@example.com"}]},
        db_connection=MySQLConnectionInfo(
            host="stored.example.com",
            port=3307,
            database="stored_db",
            username="stored_user",
            password="stored_pass",
        ),
    )

    monkeypatch.setattr(projects.store, "get", lambda _project_id: project)

    captured = {}

    def fake_execute_insert(project_obj, host, port, database, username, password):
        captured["host"] = host
        captured["port"] = port
        captured["database"] = database
        captured["username"] = username
        captured["password"] = password
        return 1

    monkeypatch.setattr(projects, "execute_insert", fake_execute_insert)

    response = projects.export_data(
        "proj-3",
        ExportRequest(
            format="insert",
            connection=MySQLConnectionRequest(host="", port=3306, database="", username="", password=""),
        ),
    )

    assert response["rows_inserted"] == 1
    assert captured["host"] == "stored.example.com"
    assert captured["port"] == 3307
    assert captured["database"] == "stored_db"
    assert captured["username"] == "stored_user"
    assert captured["password"] == "stored_pass"
