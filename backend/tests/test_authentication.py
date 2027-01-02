from uuid import uuid4

from fastapi.testclient import TestClient

from app.api import auth as auth_api
from app.api.projects import store
from app.main import app
from app.auth.session import (
    create_oauth_state,
    create_session_token,
    verify_oauth_state,
    verify_session_token,
)
from app.config import settings


def test_session_token_round_trip():
    token = create_session_token("user-123")
    assert verify_session_token(token) == "user-123"


def test_oauth_state_round_trip_and_cookie_binding():
    state = create_oauth_state()
    assert verify_oauth_state(state, state)
    assert not verify_oauth_state("different-state", state)
    assert not verify_oauth_state(state, None)


def test_register_login_and_logout():
    client = TestClient(app)
    email = "authentication-test@example.com"

    existing = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123"},
    )
    if existing.status_code == 200:
        client.post("/api/auth/logout")

    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "Authentication Test",
        },
    )
    assert response.status_code in {201, 409}

    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["email"] == email

    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == email

    response = client.post("/api/auth/logout")
    assert response.status_code == 200

    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_invalid_password_is_rejected():
    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        json={"email": "authentication-test@example.com", "password": "WrongPassword123"},
    )
    assert response.status_code in {401, 422}


def test_project_list_and_detail_are_scoped_to_authenticated_owner():
    suffix = f"project-scope-{uuid4()}@example.com"
    first_user = TestClient(app)
    registered = first_user.post(
        "/api/auth/register",
        json={"email": suffix, "password": "Password123"},
    )
    if registered.status_code == 409:
        first_user.post("/api/auth/login", json={"email": suffix, "password": "Password123"})

    created = first_user.post(
        "/api/projects",
        json={"name": "Owned project", "description": "Test", "project_type": "custom"},
    )
    assert created.status_code == 200
    project_id = created.json()["id"]
    assert project_id in {project.id for project in store.list_all()}

    second_user = TestClient(app)
    second_email = f"other-project-scope-{uuid4()}@example.com"
    response = second_user.post(
        "/api/auth/register",
        json={"email": second_email, "password": "Password123"},
    )
    if response.status_code == 409:
        second_user.post(
            "/api/auth/login",
            json={"email": second_email, "password": "Password123"},
        )

    assert all(item["id"] != project_id for item in second_user.get("/api/projects").json())
    assert second_user.get(f"/api/projects/{project_id}").status_code == 404

    owned_project = first_user.get(f"/api/projects/{project_id}")
    assert owned_project.status_code == 200
    assert "db_connection" not in owned_project.json()


def test_google_callback_creates_session_and_redirects_to_dashboard(monkeypatch):
    email = f"google-{uuid4()}@example.com"

    class MockResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    class MockGoogleClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return MockResponse(200, {"access_token": "test-access-token"})

        async def get(self, *_args, **_kwargs):
            return MockResponse(
                200,
                {
                    "sub": f"google-sub-{uuid4()}",
                    "email": email,
                    "email_verified": True,
                    "name": "Google Test",
                },
            )

    monkeypatch.setattr(auth_api.httpx, "AsyncClient", lambda **_kwargs: MockGoogleClient())
    client = TestClient(app)
    state = create_oauth_state()
    client.cookies.set("google_oauth_state", state, path="/api/auth/google")

    response = client.get(
        "/api/auth/google/callback",
        params={"code": "test-code", "state": state},
        follow_redirects=False,
    )

    assert response.status_code == 307
    assert response.headers["location"] == (
        f"{settings.frontend_url.rstrip('/')}/dashboard?authenticated=1"
    )
    assert settings.auth_cookie_name in response.cookies
    assert client.get("/api/auth/me").json()["email"] == email
