from uuid import uuid4

from fastapi.testclient import TestClient

from app.api import projects as projects_api
from app.main import app
from app.models.domain import SchemaAgentReport, SchemaModel, TableModel
from app.schema.parser import analyze_schema, parse_sql_schema


def test_parse_postgres_schema_preserves_foreign_keys_and_indexes():
    schema = parse_sql_schema(
        """
        CREATE TABLE users (id SERIAL, PRIMARY KEY (id));
        CREATE TABLE posts (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
        CREATE INDEX idx_posts_user ON posts (user_id);
        """,
        dialect="postgres",
    )

    posts = next(table for table in schema.tables if table.name == "posts")
    assert posts.foreign_keys[0].referenced_table == "users"
    assert posts.indexes == ["user_id"]
    users = next(table for table in schema.tables if table.name == "users")
    assert users.columns[0].primary_key is True
    assert schema.relationships[0].to_table == "posts"
    assert schema.dependency_order == ["users", "posts"]


def test_parse_mysql_schema_preserves_defaults_auto_increment_and_indexes():
    schema = parse_sql_schema(
        """
        CREATE TABLE users (
            id INT PRIMARY KEY AUTO_INCREMENT,
            role ENUM('admin', 'member') NOT NULL DEFAULT 'member'
        );
        CREATE INDEX idx_users_role ON users (role);
        """,
        dialect="mysql",
    )

    users = schema.tables[0]
    assert users.columns[0].auto_increment is True
    assert users.columns[1].default == "'member'"
    assert users.indexes == ["role"]
    assert not analyze_schema(schema, dialect="mysql").errors


def test_parse_schema_rejects_sql_without_create_table():
    try:
        parse_sql_schema("SELECT 1", dialect="mysql")
    except ValueError as error:
        assert "CREATE TABLE" in str(error)
    else:
        raise AssertionError("SQL without CREATE TABLE should be rejected")


def test_schema_validation_rejects_invalid_column_types():
    schema = SchemaModel(
        tables=[
            TableModel(
                name="users",
                columns=[
                    {
                        "name": "id",
                        "data_type": "INTEGER); DROP TABLE users; --",
                        "primary_key": True,
                    }
                ],
            )
        ]
    )

    report = analyze_schema(schema, dialect="postgres")
    assert any("invalid data type" in error for error in report.errors)


def test_schema_versions_restore_to_draft_without_overwriting_current():
    client = TestClient(app)
    email = f"workspace-{uuid4()}@example.com"
    registration = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123"},
    )
    assert registration.status_code == 201

    created = client.post(
        "/api/projects",
        json={"name": "Workspace project", "description": "", "project_type": "custom"},
    )
    project_id = created.json()["id"]
    parsed = client.post(
        f"/api/projects/{project_id}/schema/parse",
        json={
            "dialect": "postgres",
            "sql": "CREATE TABLE users (id SERIAL PRIMARY KEY);",
        },
    )
    assert parsed.status_code == 200
    assert parsed.json()["schema"]["tables"][0]["name"] == "users"
    assert client.get(f"/api/projects/{project_id}").json()["db_schema"] is None

    original_schema = SchemaModel(
        tables=[
            TableModel(
                name="users",
                columns=[{"name": "id", "data_type": "INTEGER", "primary_key": True}],
            )
        ]
    ).model_dump()

    first = client.post(
        f"/api/projects/{project_id}/schema/versions",
        json={"schema": original_schema, "dialect": "postgres", "description": "Initial"},
    )
    assert first.status_code == 200
    first_version_id = first.json()["version"]["id"]

    changed_schema = {
        **original_schema,
        "tables": [
            *original_schema["tables"],
            {"name": "orders", "columns": [{"name": "id", "data_type": "INTEGER", "primary_key": True}]},
        ],
    }
    second = client.post(
        f"/api/projects/{project_id}/schema/versions",
        json={"schema": changed_schema, "dialect": "postgres", "description": "Add orders"},
    )
    assert second.status_code == 200
    second_version_id = second.json()["version"]["id"]
    invalid_save = client.post(
        f"/api/projects/{project_id}/schema/versions",
        json={
            "schema": {
                **changed_schema,
                "tables": [
                    {
                        "name": "invalid",
                        "columns": [
                            {
                                "name": "id",
                                "data_type": "INTEGER); DROP TABLE users; --",
                                "primary_key": True,
                            }
                        ],
                    }
                ],
            },
            "dialect": "postgres",
        },
    )
    assert invalid_save.status_code == 400

    restored = client.post(
        f"/api/projects/{project_id}/schema/versions/{first_version_id}/restore"
    )
    assert restored.status_code == 200
    assert restored.json()["requires_save"] is True
    assert restored.json()["schema"]["tables"][0]["name"] == "users"

    current = client.get(f"/api/projects/{project_id}")
    assert current.json()["current_schema_version"] == 2
    assert len(current.json()["db_schema"]["tables"]) == 2

    versions = client.get(f"/api/projects/{project_id}/schema/versions").json()
    assert versions["current_version_id"] == second_version_id
    assert [item["version_number"] for item in versions["versions"]] == [2, 1]

    other = TestClient(app)
    other_email = f"other-workspace-{uuid4()}@example.com"
    assert other.post(
        "/api/auth/register",
        json={"email": other_email, "password": "Password123"},
    ).status_code == 201
    assert other.get(f"/api/projects/{project_id}/schema/versions").status_code == 404


def test_ai_analysis_receives_draft_without_modifying_saved_schema(monkeypatch):
    client = TestClient(app)
    email = f"workspace-ai-{uuid4()}@example.com"
    assert client.post(
        "/api/auth/register",
        json={"email": email, "password": "Password123"},
    ).status_code == 201
    project_id = client.post(
        "/api/projects",
        json={"name": "AI draft context", "description": "", "project_type": "custom"},
    ).json()["id"]
    saved_schema = {
        "tables": [{"name": "users", "columns": [{"name": "id", "data_type": "INTEGER", "primary_key": True}]}],
        "relationships": [],
        "dependency_order": ["users"],
    }
    assert client.post(
        f"/api/projects/{project_id}/schema/versions",
        json={"schema": saved_schema, "dialect": "postgres"},
    ).status_code == 200
    draft_schema = {
        **saved_schema,
        "tables": [
            *saved_schema["tables"],
            {"name": "orders", "columns": [{"name": "id", "data_type": "INTEGER", "primary_key": True}]},
        ],
    }

    class DraftContextAgent:
        def analyze_schema(self, project):
            assert len(project.db_schema.tables) == 2
            return SchemaAgentReport(mode="rule-based", findings=[])

    monkeypatch.setattr(projects_api, "AIAgent", DraftContextAgent)
    response = client.post(
        f"/api/projects/{project_id}/ai/analyze",
        json={"schema": draft_schema},
    )
    assert response.status_code == 200
    assert response.json()["mode"] == "rule-based"
    current = client.get(f"/api/projects/{project_id}").json()
    assert [table["name"] for table in current["db_schema"]["tables"]] == ["users"]
