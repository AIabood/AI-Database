# Authentication API Reference

## Actual Authentication Endpoints

The reviewed backend now contains the authentication endpoints below.

## Registered API Routers

The application main module mounts only:

- Project routes under `/api/projects`
- A classification route
- A health route

## `POST /api/auth/register`

Purpose: Register an Email/Password account.

Authentication: None.

Request body:

```json
{
  "email": "user@example.com",
  "password": "minimum-8-characters",
  "full_name": "optional"
}
```

Success: HTTP 201 JSON and an HTTP-only session cookie.

```json
{
  "user": {},
  "message": "Account created"
}
```

Errors:

- HTTP 422 for invalid email or password length.
- HTTP 409 for an existing normalized email.

## `POST /api/auth/login`

Purpose: Authenticate an existing Email/Password account.

Authentication: None.

Request body:

```json
{
  "email": "user@example.com",
  "password": "password"
}
```

Success: HTTP 200 JSON and an HTTP-only session cookie.

Errors:

- HTTP 401 for invalid email/password.
- HTTP 422 for malformed input.

## `POST /api/auth/logout`

Purpose: Clear the application session cookie.

Authentication: Not required.

Response:

```json
{
  "message": "Logged out"
}
```

## `GET /api/auth/me`

Purpose: Return the current authenticated user.

Authentication: Session cookie.

Success:

```json
{
  "id": "string",
  "email": "string",
  "full_name": "string or null",
  "email_verified": true,
  "identities": []
}
```

Error:

- HTTP 401 if the session is missing, invalid, expired, or inactive.

## `GET /api/auth/identities`

Purpose: List linked authentication methods.

Authentication: Session cookie.

## `DELETE /api/auth/identities/{provider}`

Purpose: Disconnect `EMAIL_PASSWORD` or `GOOGLE`.

Authentication: Session cookie.

Errors:

- HTTP 400 for an unsupported provider.
- HTTP 404 if the provider is not linked.
- HTTP 409 if it is the final login method.

## `GET /api/auth/google/start`

Purpose: Redirect the browser to Google authorization.

Authentication: None.

Google configuration is required. Otherwise HTTP 503.

The backend sets an HTTP-only OAuth state cookie before redirecting.

## `GET /api/auth/google/callback`

Purpose: Exchange the authorization code, retrieve Google profile, link/create the account, and create a session.

Authentication: OAuth state cookie plus callback `state` parameter.

Query parameters:

- `code`
- `state`
- `error` on user/provider failure

Errors:

- HTTP 400 for missing code/state or invalid OAuth state.
- HTTP 401 for token/profile failure or unverified email.
- Redirect with `auth_error` for a Google user/provider error.

Relevant project route behavior is shown below because it can be mistaken for account authentication.

## `POST /api/projects`

Purpose: Create an in-memory project.

Authentication: None.

Request body:

```json
{
  "name": "string",
  "description": "string",
  "project_type": "ecommerce | crm | hospital | university | blog | custom"
}
```

Response:

```json
{
  "id": "project UUID",
  "name": "string",
  "description": "string"
}
```

Possible errors:

- FastAPI 422 for invalid or missing required fields
- 400-level or 500-level errors if project creation fails

No user account or owner identity is created.

## `GET /api/projects`

Purpose: List all projects in process memory.

Authentication: None.

Response:

```json
[
  {
    "id": "string",
    "name": "string",
    "description": "string",
    "type": "string"
  }
]
```

No ownership or authorization filtering is applied.

## `POST /api/projects/{project_id}/schema/connect`

Purpose: Authenticate a backend connection to a target MySQL database and introspect it.

Authentication: None.

Request body:

```json
{
  "host": "string",
  "port": 3306,
  "database": "string",
  "username": "string",
  "password": "string"
}
```

Response:

```json
{
  "schema": {},
  "analysis": {}
}
```

Possible errors:

- HTTP 400 with `detail: "Connection failed: <exception>"` for MySQL connection failure

This endpoint does not authenticate a SeedForge user. The submitted password is a target MySQL password.

## `POST /api/projects/{project_id}/export`

Purpose: Export generated data or perform direct MySQL insert.

Authentication: None.

Request body:

```json
{
  "format": "sql | csv | json | insert",
  "connection": {
    "host": "string",
    "port": 3306,
    "database": "string",
    "username": "string",
    "password": "string"
  }
}
```

The `connection` object is optional for `insert`; if absent, the project connection or defaults may be used.

Possible errors:

- HTTP 400 if no generated data exists
- HTTP 400 if direct insert lacks a connection
- HTTP 400 for MySQL data or operational errors
- HTTP 400 for unknown export format

## `GET /health`

Purpose: Basic service health check.

Authentication: None.

Response:

```json
{
  "status": "ok",
  "service": "seedforge"
}
```

## Password Reset and Email Verification

No password-reset endpoints or Email/Password email-verification endpoints exist.

## Authentication Headers and Cookies

No authentication endpoints or middleware require or create:

- `Authorization`
- Bearer tokens
- Session cookies
- CSRF tokens
- Refresh tokens

CORS is configured with `allow_credentials=true`, but this does not represent implemented authenticated cookies or sessions.
