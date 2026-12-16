from typing import Any

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_current_user, get_session_id_from_request
from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_login_rate_limit
from app.core.security import clear_session_cookie, set_session_cookie
from app.schemas.auth import LoginRequest
from app.schemas.common import ok_response
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", dependencies=[Depends(enforce_login_rate_limit)])
async def login(
    payload: LoginRequest,
    response: Response,
    old_sid: str | None = Depends(get_session_id_from_request),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    # Regeneración estricta de sesión: invalida cualquier sesión anterior del navegador
    if old_sid:
        await auth_service.logout_session(old_sid)

    user, new_sid = await auth_service.login_user(payload, settings)
    set_session_cookie(response, new_sid, settings, remember_me=payload.recordarme)
    return ok_response(data={"user": user}, message="Inicio de sesión exitoso.")


@router.post("/logout")
async def logout(
    response: Response,
    sid: str | None = Depends(get_session_id_from_request),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    await auth_service.logout_session(sid)
    clear_session_cookie(response, settings)
    return ok_response(message="Sesión cerrada correctamente.")


@router.get("/me")
async def me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return ok_response(data={"user": user})
