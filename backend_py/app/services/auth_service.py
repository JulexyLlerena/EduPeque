from typing import Any

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    build_session_payload,
    generate_session_id,
    verify_password_constant_time,
)
from app.repositories import auth_repository
from app.schemas.auth import LoginRequest


def _assert_active_profile(user: dict[str, Any]) -> None:
    if not user.get("activo"):
        raise AppError(401, "Tu sesión ya no es válida o el usuario fue desactivado.")

    rol = user.get("rol")
    if rol == "DOCENTE" and (not user.get("docente_id") or not user.get("docente_activo")):
        raise AppError(403, "El perfil docente se encuentra desactivado.")
    if rol == "DECE" and (not user.get("personal_dece_id") or not user.get("dece_activo")):
        raise AppError(403, "El perfil DECE se encuentra desactivado.")
    if rol == "REPRESENTANTE" and (
        not user.get("representante_id") or not user.get("representante_activo")
    ):
        raise AppError(403, "El perfil de representante se encuentra desactivado.")


def build_public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "correo": user["correo"],
        "nombres": user["nombres"],
        "apellidos": user["apellidos"],
        "rol": user["rol"],
        "docenteId": user.get("docente_id"),
        "esAdministrador": bool(user.get("es_administrador")),
        "especialidad": user.get("especialidad"),
        "personalDeceId": user.get("personal_dece_id"),
        "representanteId": user.get("representante_id"),
    }


async def login_user(payload: LoginRequest, settings: Settings) -> tuple[dict[str, Any], str]:
    user = await auth_repository.find_user_by_email_with_profiles(payload.correo)
    stored_hash = user.get("password_hash") if user else None

    # Se ejecuta siempre bcrypt.checkpw antes de validar rol/estado para evitar enumeración temporal
    password_ok = verify_password_constant_time(payload.password, stored_hash)
    if not user or not password_ok or not user.get("activo"):
        raise AppError(401, "Correo o contraseña incorrectos.")

    if payload.rol and user["rol"] != payload.rol:
        raise AppError(403, "Tu cuenta no corresponde al perfil seleccionado.")

    _assert_active_profile(user)

    await auth_repository.update_last_access(user["id"])

    public_user = build_public_user(user)
    session_user = {
        "id": user["id"],
        "rol": user["rol"],
        "docenteId": user.get("docente_id"),
        "esAdministrador": bool(user.get("es_administrador")),
        "personalDeceId": user.get("personal_dece_id"),
        "representanteId": user.get("representante_id"),
    }
    sid = generate_session_id()
    sess_json, expire_at = build_session_payload(session_user, settings, payload.recordarme)
    await auth_repository.create_session(sid, sess_json, expire_at)

    return public_user, sid


async def authenticate_session_cookie(sid: str | None, settings: Settings) -> dict[str, Any]:
    if not sid:
        raise AppError(401, "Debes iniciar sesión para continuar.")

    session_row = await auth_repository.get_active_session(sid)
    if not session_row:
        raise AppError(401, "Debes iniciar sesión para continuar.")

    sess_data = session_row.get("sess") or {}
    session_user = sess_data.get("user") if isinstance(sess_data, dict) else None
    user_id = session_user.get("id") if isinstance(session_user, dict) else None
    if not user_id:
        await auth_repository.delete_session(sid)
        raise AppError(401, "Tu sesión ya no es válida.")

    user = await auth_repository.find_user_by_id_with_profiles(int(user_id))
    if not user or not user.get("activo"):
        await auth_repository.delete_session(sid)
        raise AppError(401, "Tu sesión ya no es válida o el usuario fue desactivado.")

    try:
        _assert_active_profile(user)
    except AppError:
        await auth_repository.delete_session(sid)
        raise

    await auth_repository.touch_session(sid, settings.session_ttl_seconds)

    return {
        "id": user["id"],
        "correo": user["correo"],
        "nombres": user["nombres"],
        "apellidos": user["apellidos"],
        "rol": user["rol"],
        "docenteId": user.get("docente_id"),
        "esAdministrador": bool(user.get("es_administrador")),
        "personalDeceId": user.get("personal_dece_id"),
        "representanteId": user.get("representante_id"),
    }


async def logout_session(sid: str | None) -> None:
    if sid:
        await auth_repository.delete_session(sid)
