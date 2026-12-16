import base64
import hashlib
import hmac
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import unquote, urlparse

import bcrypt
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import Settings, get_settings

SESSION_COOKIE_NAME = "edupeque.sid"
# Hash bcrypt ficticio precalculado para igualar tiempos ante correos inexistentes (evita enumeración)
DUMMY_BCRYPT_HASH = bcrypt.hashpw(
    b"edupeque_dummy_constant_time_check", bcrypt.gensalt(rounds=12)
).decode("utf-8")
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
MAX_JSON_BODY_BYTES = 262_144


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def verify_password_constant_time(plain_password: str, password_hash: str | None) -> bool:
    target_hash = password_hash or DUMMY_BCRYPT_HASH
    matches = verify_password(plain_password, target_hash)
    return bool(password_hash) and matches


def hash_password(plain_password: str, rounds: int = 12) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=rounds)).decode("utf-8")


def _sign_sid(sid: str, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), sid.encode("utf-8"), hashlib.sha256).digest()
    sig = base64.b64encode(digest).decode("ascii").rstrip("=")
    return f"s:{sid}.{sig}"


def unsign_sid(cookie_value: str | None, secret: str) -> str | None:
    if not cookie_value:
        return None
    cleaned = unquote(cookie_value.strip())
    if len(cleaned) >= 2 and cleaned.startswith('"') and cleaned.endswith('"'):
        cleaned = cleaned[1:-1]
    if not cleaned.startswith("s:") or "." not in cleaned:
        return None
    raw = cleaned[2:]
    sid, sep, provided_sig = raw.rpartition(".")
    if not sep or not sid or not provided_sig:
        return None
    expected_full = _sign_sid(sid, secret)
    if hmac.compare_digest(cleaned, expected_full):
        return sid
    return None


def generate_session_id() -> str:
    return secrets.token_urlsafe(32)


def set_session_cookie(
    response: Response,
    sid: str,
    settings: Settings,
    remember_me: bool = False,
) -> None:
    signed_value = _sign_sid(sid, settings.session_secret.get_secret_value())
    cookie_kwargs: dict[str, Any] = {
        "key": SESSION_COOKIE_NAME,
        "value": signed_value,
        "httponly": True,
        "path": "/",
        "samesite": "none" if settings.is_production else "lax",
        "secure": settings.is_production,
    }
    if remember_me:
        cookie_kwargs["max_age"] = settings.session_ttl_seconds
    response.set_cookie(**cookie_kwargs)


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
    )


def build_session_payload(
    user_session: dict[str, Any], settings: Settings, remember_me: bool
) -> tuple[str, datetime]:
    ttl_seconds = settings.session_ttl_seconds
    now = datetime.now(UTC)
    expire_at = now + timedelta(seconds=ttl_seconds)
    cookie_meta: dict[str, Any] = {
        "originalMaxAge": settings.session_max_age_ms if remember_me else None,
        "expires": expire_at.isoformat() if remember_me else False,
        "secure": settings.is_production,
        "httpOnly": True,
        "path": "/",
        "sameSite": "none" if settings.is_production else "lax",
    }
    payload = {"cookie": cookie_meta, "user": user_session}
    return json.dumps(payload), expire_at


def _extract_origin(header_value: str | None) -> str | None:
    if not header_value:
        return None
    parsed = urlparse(header_value)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def is_trusted_request_origin(request: Request, settings: Settings) -> bool:
    origin = _extract_origin(request.headers.get("origin"))
    referer_origin = _extract_origin(request.headers.get("referer"))
    candidate = origin or referer_origin

    # Clientes no navegador (p. ej. TestClient/httpx/curl sin Origin ni Referer)
    if candidate is None:
        return True

    allowed = {o.lower() for o in settings.allowed_origins}
    host = request.headers.get("host")
    if host:
        scheme = request.url.scheme.lower() or "http"
        allowed.add(f"{scheme}://{host.lower()}")
        allowed.add(f"http://{host.lower()}")
        allowed.add(f"https://{host.lower()}")

    return candidate in allowed


class SecurityAndCsrfMiddleware(BaseHTTPMiddleware):
    """Aplica cabeceras de seguridad HTTP y validación estricta de origen (CSRF) en mutaciones."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        settings = get_settings()

        if request.url.path.startswith("/api/") and request.method in MUTATING_METHODS:
            if not is_trusted_request_origin(request, settings):
                return JSONResponse(
                    status_code=403,
                    content={
                        "ok": False,
                        "message": "Origen de solicitud no autorizado (protección CSRF).",
                    },
                )
            content_length = request.headers.get("content-length")
            if (
                content_length
                and content_length.isdigit()
                and int(content_length) > MAX_JSON_BODY_BYTES
            ):
                return JSONResponse(
                    status_code=413,
                    content={
                        "ok": False,
                        "message": "El cuerpo de la solicitud excede el tamaño máximo (256 KB).",
                    },
                )
            body = await request.body()
            if len(body) > MAX_JSON_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={
                        "ok": False,
                        "message": "El cuerpo de la solicitud excede el tamaño máximo (256 KB).",
                    },
                )

        response = await call_next(request)

        connect_sources = " ".join(["'self'", *settings.allowed_origins])
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "font-src 'self'; "
                f"connect-src {connect_sources}"
            ),
        )
        return response
