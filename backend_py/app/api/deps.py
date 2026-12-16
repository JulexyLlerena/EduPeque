from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.security import SESSION_COOKIE_NAME, unsign_sid
from app.services import auth_service


def get_session_id_from_request(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> str | None:
    raw_cookie = request.cookies.get(SESSION_COOKIE_NAME)
    return unsign_sid(raw_cookie, settings.session_secret.get_secret_value())


async def get_current_user(
    sid: str | None = Depends(get_session_id_from_request),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return await auth_service.authenticate_session_cookie(sid, settings)


def require_role(*allowed_roles: str) -> Callable[..., Coroutine[Any, Any, dict[str, Any]]]:
    async def _dependency(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user.get("rol") not in allowed_roles:
            raise AppError(403, "No tienes permisos para acceder a este recurso.")
        return user

    return _dependency


async def require_docente_admin(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    if not user.get("esAdministrador"):
        raise AppError(403, "Esta acción requiere permisos de docente administrador.")
    return user
