# Google OAuth Configuration

## Current Status

Google OAuth is implemented with direct server-side HTTP calls. It requires credentials from Google Cloud.

## Google Console Values

The repository contains no Google OAuth client values.

| Item | Current status |
|---|---|
| Google Client ID | `GOOGLE_CLIENT_ID` |
| Google Client Secret | `GOOGLE_CLIENT_SECRET` |
| Authorized JavaScript origin | Frontend origin, for example `http://localhost:3000` |
| Authorized redirect URI | `GOOGLE_REDIRECT_URI` |
| Backend callback endpoint | `/api/auth/google/callback`, exposed through Next rewrite |
| Frontend callback route | None; callback is handled by FastAPI |

Do not place Google secrets in frontend code or commit them to source control.

## Existing Environment Variables

The following environment variables are currently defined in [backend/.env.example](../backend/.env.example):

- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `APP_ENV`
- `CORS_ORIGINS`
- `DATABASE_URL`
- `AUTH_SECRET`
- `AUTH_COOKIE_NAME`
- `AUTH_SESSION_HOURS`
- `FRONTEND_URL`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`

These are not Google OAuth variables.

Required Google names:

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REDIRECT_URI`
- `GOOGLE_OAUTH_CALLBACK_URL`

These names are **not implemented** and should not be treated as existing configuration unless the implementation is later added.

## Callback URL

Development default:

```text
FRONTEND_URL=http://localhost:3000
GOOGLE_REDIRECT_URI=http://localhost:3000/api/auth/google/callback
Authorized origin=http://localhost:3000
```

The Next rewrite forwards `/api/auth/google/callback` to FastAPI on port 8000.

## Replit Preview URLs

No Replit-specific host detection or dynamic redirect construction is implemented.

Replit Preview or production deployments must set the exact public frontend origin and matching `GOOGLE_REDIRECT_URI`.

## Development and Production

No development callback URL or production callback URL is defined.

Current CORS configuration is:

```text
CORS_ORIGINS
Default: http://localhost:3000
```

This CORS setting does not represent a Google OAuth callback or authorized redirect URI.
