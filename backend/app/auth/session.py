import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import Request

from app.config import settings


def _encode(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(value: str) -> dict | None:
    try:
        padding = "=" * (-len(value) % 4)
        raw = base64.urlsafe_b64decode((value + padding).encode("ascii"))
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def create_session_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": int(time.time()) + settings.auth_session_hours * 3600,
        "nonce": secrets.token_urlsafe(12),
    }
    encoded = _encode(payload)
    signature = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded}.{signature}"


def verify_session_token(token: str) -> str | None:
    try:
        encoded, signature = token.rsplit(".", 1)
    except ValueError:
        return None

    expected = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None

    payload = _decode(encoded)
    if not payload or payload.get("exp", 0) < int(time.time()):
        return None
    return payload.get("sub")


def get_session_user_id(request: Request) -> str | None:
    token = request.cookies.get(settings.auth_cookie_name)
    return verify_session_token(token) if token else None


def create_oauth_state() -> str:
    payload = {"state": secrets.token_urlsafe(32), "exp": int(time.time()) + 600}
    encoded = _encode(payload)
    signature = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded}.{signature}"


def verify_oauth_state(value: str, cookie_value: str | None) -> bool:
    if not cookie_value or not hmac.compare_digest(value, cookie_value):
        return False
    try:
        encoded, signature = cookie_value.rsplit(".", 1)
    except ValueError:
        return False
    expected = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    payload = _decode(encoded)
    return bool(
        payload
        and payload.get("state")
        and payload.get("exp", 0) >= int(time.time())
    )
