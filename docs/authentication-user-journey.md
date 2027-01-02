# Authentication User Journey

## Scope

No implemented authentication journey exists in the current source. The diagrams below show the actual absence of authentication and distinguish it from target design described in the system design document.

## A. Email & Password Login

```mermaid
sequenceDiagram
    participant U as User
    participant F as Login Page
    participant API as FastAPI
    participant DB as Platform Database

    U->>F: Open /login
    U->>F: Enter email and password
    F->>API: POST /api/auth/login
    API->>DB: Find normalized email and EMAIL_PASSWORD identity
    DB-->>API: User and password hash
    API->>API: Bcrypt verify password
    alt Valid
        API-->>F: HTTP 200 + signed HTTP-only cookie
        F->>F: Redirect to /
    else Invalid
        API-->>F: HTTP 401
        F-->>U: Display error
    end
```

The actual MySQL database password journey is separate:

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant API as FastAPI Backend
    participant DB as Target MySQL Database

    U->>F: Enter target database host, port, name, username, password
    F->>F: Display password input
    F->>API: POST /api/projects/{project_id}/schema/connect
    API->>DB: Open PyMySQL connection with supplied credentials
    alt Connection succeeds
        DB-->>API: INFORMATION_SCHEMA metadata
        API-->>F: HTTP 200 with schema and analysis
    else Connection fails
        DB-->>API: Connection exception
        API-->>F: HTTP 400 Connection failed
    end
```

This flow authenticates the backend against a target MySQL database. It does not create or validate a SeedForge user account.

## B. Google OAuth Login

```mermaid
sequenceDiagram
    participant U as User
    participant SF as SeedForge Frontend
    participant API as SeedForge Backend
    participant G as Google OAuth
    participant DB as Platform Database

    U->>SF: Click Continue with Google
    SF->>API: GET /api/auth/google/start
    API->>API: Create signed, expiring OAuth state
    API-->>SF: Set state cookie and redirect
    SF->>G: Authorization request
    alt User grants access
        G-->>SF: Redirect with code and state
        SF->>API: GET /api/auth/google/callback
        API->>API: Verify state cookie/query
        API->>G: Exchange code for access token
        G-->>API: Access token
        API->>G: Retrieve OpenID userinfo
        G-->>API: sub, email, email_verified, name
        API->>API: Require verified email and subject
        API->>DB: Find Google identity or email
        alt Existing account
            DB-->>API: Existing user
            API->>DB: Link Google identity if absent
        else New account
            API->>DB: Create user and Google identity
        end
        API-->>SF: Signed HTTP-only session cookie and redirect /
        SF-->>U: Authenticated wizard
    else Authorization denied or failed
        G-->>SF: Redirect with error
        SF->>API: Callback with error
        API-->>SF: Redirect /?auth_error=...
    end
```

## C. Account Linking

```mermaid
flowchart TD
    U[Authenticated User] --> V[View identities via /api/auth/me]
    V --> P[Linked methods]
    P --> L{Want to add Google?}
    L -->|Yes| GS[Start Google OAuth]
    GS --> GC[Callback]
    GC --> E{Email matches existing account?}
    E -->|Yes| LINK[Link Google identity]
    E -->|No| NEW[Create account and Google identity]
    P --> D{Want to disconnect?}
    D -->|Yes| DEL[DELETE /api/auth/identities/provider]
    DEL --> C{Only one identity remains?}
    C -->|Yes| BLOCK[HTTP 409 - keep last method]
    C -->|No| REMOVE[Remove identity]
```

## Current Frontend Journey

```mermaid
flowchart TD
    U[User] --> W[Welcome screen]
    W --> C[Enter target MySQL credentials]
    C --> API[POST schema/connect]
    API -->|Success| P[Create or open project]
    API -->|Failure| E[Display connection error]
    P --> I[Import schema]
    I --> A[Analyze schema]
    A --> AI[Optional AI understanding]
    AI --> G[Configure and generate data]
```

There is no login gate between opening SeedForge and entering this journey.
