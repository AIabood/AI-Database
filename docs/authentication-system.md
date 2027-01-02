# Authentication System

## Documentation Scope

This document describes only authentication behavior that exists in the current SeedForge source code.

The current implementation includes:

- Email/Password registration and login
- Google OAuth start/callback
- Signed, HTTP-only session cookies
- Account identities for Email/Password and Google
- Account identity disconnection
- Authentication protection for project API routes

The password inputs used for target MySQL connections are separate from SeedForge account passwords.

## Technologies Actually Used

### Backend

- FastAPI
- Pydantic/Pydantic Settings
- CORS middleware
- SQLAlchemy
- SQLite locally or PostgreSQL when `DATABASE_URL` is set
- Bcrypt password hashing
- HTTP-only signed session cookies
- HTTPX for Google OAuth server-side calls
- An in-memory `ProjectStore`
- OpenAI SDK for AI features
- PyMySQL for target MySQL connections

No JWT library or third-party OAuth SDK is used. Google OAuth is implemented with direct authorization/token/userinfo HTTP endpoints.

### Frontend

- Next.js 15
- React 19
- Browser `fetch` calls
- React state for page state

No NextAuth/Auth.js, Firebase Auth, Clerk, Supabase Auth, Google Identity Services, OAuth redirect library, or authentication state provider is present.

## Authentication Architecture

The application now has a login page and gates the root wizard through `GET /api/auth/me`.

Project data is still process-local and in-memory:

```text
ProjectStore._projects
```

Projects are keyed by UUID. Project ownership is not yet persisted in the project store.

The backend is registered in [backend/app/main.py](../backend/app/main.py). It mounts only project and classification routers.

## Email & Password Authentication

### Registration

`POST /api/auth/register` creates a normalized-email user and an `EMAIL_PASSWORD` identity.

The backend rejects duplicate emails with HTTP 409.

### Login

`POST /api/auth/login` validates the normalized email and the password through the `EMAIL_PASSWORD` identity.

MySQL credentials entered in the wizard remain target-database credentials:

- Sent to `POST /api/projects/{project_id}/schema/connect`
- Stored as a `MySQLConnectionInfo` in the in-memory project object
- Used later for target database operations

They are not application account credentials.

### Password Hashing

SeedForge account passwords are hashed with Bcrypt and stored only in `AuthIdentity.password_hash`.

MySQL target passwords are held in memory as plain project model fields and are not account-password hashes.

### Invalid Credentials

Login failures return HTTP 401 with `Invalid email or password`.

For MySQL connection attempts, the backend catches the connection exception and returns:

```text
HTTP 400
detail: "Connection failed: <exception>"
```

For direct INSERT operations, MySQL operational/data errors are converted into HTTP 400 responses with an `"Insert failed"` detail.

### Existing Account Behavior

A duplicate registration returns HTTP 409.

### Error Handling

Frontend API helpers generally parse a non-2xx response and raise an `Error` containing `detail` when available.

The backend uses FastAPI `HTTPException` and returns standard JSON error bodies such as:

```json
{
  "detail": "..."
}
```

There are no authentication-specific error codes or unauthorized responses.

### Session and Persistence

The backend creates a signed session token in an HTTP-only cookie.

The token contains user ID, expiration, and a nonce. It is HMAC-SHA256 signed using `AUTH_SECRET`.

Cookie settings:

- `httponly=true`
- `samesite=lax`
- `secure=true` in production
- configured lifetime from `AUTH_SESSION_HOURS`

There is no JWT or server-side session table.

## Google OAuth Authentication

Google OAuth is implemented with:

- `GET /api/auth/google/start`
- `GET /api/auth/google/callback`
- Google authorization and token endpoints
- Google OpenID userinfo endpoint

The callback requires OAuth state in both the query and an HTTP-only state cookie. The state expires after 10 minutes.

The callback creates a Google identity for a new account or links Google to an existing account with the same normalized email.

## Logout

`POST /api/auth/logout` clears the session cookie.

## Account Linking

### Google to Existing Account

Implemented:

- Existing Email/Password accounts are found by normalized email and linked to Google.
- Google identities are stored in `AuthIdentity(provider="GOOGLE")`.
- Linked providers are returned by `GET /api/auth/me` and `GET /api/auth/identities`.

### Email & Password to Existing Account

`DELETE /api/auth/identities/{provider}` disconnects Google or Email/Password.

### Linked Methods Display

The backend prevents disconnecting the final remaining identity with HTTP 409.

### Disconnect Method

Implemented:

- `DELETE /api/auth/identities/{provider}` removes the matching identity.
- Supported providers are `GOOGLE` and `EMAIL_PASSWORD`.
- The method does not change the user's password or delete the user account.

### Last Login Method Protection

Implemented:

- If the account has only one identity, disconnecting it returns HTTP 409.

### Disconnection Behavior

Implemented:

- The removed provider can no longer authenticate the account.
- The account remains accessible through its remaining identity.

## Security Classification

| Area | Classification | Evidence |
|---|---|---|
| User password hashing | Implemented and verified | Bcrypt hash stored in `AuthIdentity.password_hash` |
| Password verification | Implemented and verified | Bcrypt check in login endpoint |
| OAuth state validation | Implemented and verified | HMAC-signed, expiring state cookie and query comparison |
| CSRF protection | Implemented for OAuth | OAuth state cookie/query check; no general form CSRF layer |
| Google identity verification | Implemented but not verified end-to-end | Server obtains access token and verified Google userinfo fields |
| Email verification | Partially implemented | Google callback requires `email_verified=true`; Email/Password registration does not send verification |
| Session/token security | Implemented but not fully verified | HMAC-SHA256 signed HTTP-only cookie |
| Cookie configuration | Implemented and verified | HTTP-only, Lax, Secure in production |
| OAuth nonce validation | Missing | OAuth authorization request does not use or verify a nonce |
| Account linking protections | Implemented | Google links by stable `sub` or normalized existing email |
| Unauthorized access protection | Implemented for project routes | Project router requires `get_current_user` |
| CORS | Implemented but not verified | CORS middleware is configured from `CORS_ORIGINS`, with credentials enabled |
| Target MySQL TLS | Not applicable/verified only in design | No TLS-specific application implementation for MySQL credentials |
| Parameterized MySQL operations | Implemented and verified in INSERT code | Direct INSERT uses PyMySQL parameter placeholders |

## Frontend Authentication State

The frontend calls `GET /api/auth/me` at application startup.

It redirects unauthenticated users to `/login` and stores the current user in React state for the active page.

Other wizard state remains in React component state. A refresh may reset wizard state but the session cookie restores the authenticated user.
