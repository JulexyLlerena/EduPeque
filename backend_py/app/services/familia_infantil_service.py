import csv
import io
import math
import re
from datetime import UTC, datetime
from typing import Any

from psycopg import errors as pg_errors

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import build_session_payload, generate_session_id, hash_password
from app.core.utils import INVITATION_CODE_REGEX, parse_iso_date, parse_positive_int
from app.repositories import auth_repository, familia_infantil_repository
from app.schemas.familia_infantil import (
    AvatarUpdateRequest,
    RegistroFamiliarRequest,
    ResultadoJuegoRequest,
    VincularCodigoRequest,
)

MONTH_REGEX = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


async def _ensure_representante_linked(user: dict[str, Any], alumno_id_param: str) -> int:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    representante_id = user.get("representanteId")
    if not representante_id:
        raise AppError(403, "Tu cuenta no tiene un perfil de representante activo.")

    linked = await familia_infantil_repository.is_alumno_vinculado_a_representante(
        int(representante_id), alumno_id
    )
    if not linked:
        raise AppError(403, "No tienes permisos para acceder a la información de este alumno.")
    return alumno_id


async def validar_codigo_familiar(codigo_param: str) -> dict[str, Any]:
    codigo = codigo_param.strip().upper()
    if not INVITATION_CODE_REGEX.match(codigo):
        raise AppError(400, "El código debe tener exactamente 8 caracteres alfanuméricos.")

    record = await familia_infantil_repository.validate_code_for_family(codigo)
    if not record:
        raise AppError(404, "El código no es válido o no existe.")
    if record["estado"] == "USADO":
        raise AppError(409, "Este código ya fue utilizado.")
    if record["estado"] == "REVOCADO":
        raise AppError(409, "Este código fue revocado por el docente.")
    if record["estado"] == "VENCIDO" or record["fecha_expiracion"] < datetime.now(UTC):
        raise AppError(409, "El código ha vencido. Solicita una nueva invitación al docente.")

    return {
        "valido": True,
        "codigo": record["codigo"],
        "alumnoNombre": f"{record['alumno_nombres']} {record['alumno_apellidos']}",
        "fechaExpiracion": record["fecha_expiracion"],
    }


async def registrar_familiar_y_vincular(
    payload: RegistroFamiliarRequest, settings: Settings
) -> tuple[dict[str, Any], str]:
    pw_hash = hash_password(payload.password, rounds=12)
    try:
        reg = await familia_infantil_repository.register_representante_and_link(
            correo=payload.correo,
            password_hash=pw_hash,
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            telefono_contacto=payload.telefonoContacto,
            codigo=payload.codigo,
            parentesco=payload.parentesco,
        )
    except pg_errors.UniqueViolation as exc:
        raise AppError(409, "Ya existe un usuario registrado con ese correo electrónico.") from exc

    user_row = await auth_repository.find_user_by_id_with_profiles(reg["usuario_id"])
    public_user = {
        "id": user_row["id"],
        "correo": user_row["correo"],
        "nombres": user_row["nombres"],
        "apellidos": user_row["apellidos"],
        "rol": user_row["rol"],
        "docenteId": None,
        "esAdministrador": False,
        "especialidad": None,
        "personalDeceId": None,
        "representanteId": reg["representante_id"],
    }
    session_user = {
        "id": user_row["id"],
        "rol": "REPRESENTANTE",
        "docenteId": None,
        "esAdministrador": False,
        "personalDeceId": None,
        "representanteId": reg["representante_id"],
    }
    sid = generate_session_id()
    sess_json, expire_at = build_session_payload(session_user, settings, remember_me=False)
    await auth_repository.create_session(sid, sess_json, expire_at)

    hijos = await familia_infantil_repository.list_hijos_vinculados(reg["representante_id"])
    hijo = next((h for h in hijos if h["id"] == reg["alumno_id"]), None)
    return {
        "user": public_user,
        "vinculacionId": reg["vinculacion_id"],
        "alumnoId": reg["alumno_id"],
        "alumno": hijo,
    }, sid


async def vincular_hijo(user: dict[str, Any], payload: VincularCodigoRequest) -> dict[str, Any]:
    representante_id = user.get("representanteId")
    if not representante_id:
        raise AppError(403, "Tu cuenta no tiene un perfil de representante activo.")

    alumno_id, vinculacion_id = await familia_infantil_repository.redeem_code_via_sp(
        representante_id=int(representante_id),
        codigo=payload.codigo,
        parentesco=payload.parentesco,
    )
    hijos = await familia_infantil_repository.list_hijos_vinculados(int(representante_id))
    hijo = next((h for h in hijos if h["id"] == alumno_id), None)
    return {"vinculacionId": vinculacion_id, "alumnoId": alumno_id, "alumno": hijo}


async def listar_hijos(user: dict[str, Any]) -> list[dict[str, Any]]:
    representante_id = user.get("representanteId")
    if not representante_id:
        raise AppError(403, "Tu cuenta no tiene un perfil de representante activo.")
    return await familia_infantil_repository.list_hijos_vinculados(int(representante_id))


async def get_categorias() -> list[dict[str, Any]]:
    return await familia_infantil_repository.list_categorias_activas()


async def get_resumen_hijo(
    user: dict[str, Any], alumno_id_param: str, mes_param: str | None = None
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    clean_mes = None
    if mes_param and mes_param.strip():
        clean_mes = mes_param.strip()
        if not MONTH_REGEX.match(clean_mes):
            raise AppError(400, "El filtro de mes debe tener formato YYYY-MM.")
    return await familia_infantil_repository.get_resumen_alumno_familiar(alumno_id, mes=clean_mes)


async def get_historial_hijo(
    user: dict[str, Any],
    alumno_id_param: str,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id_param: str | None = None,
    page_param: str | None = None,
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)

    clean_inicio = fecha_inicio.strip() if fecha_inicio and fecha_inicio.strip() else None
    clean_fin = fecha_fin.strip() if fecha_fin and fecha_fin.strip() else None
    if clean_inicio and not parse_iso_date(clean_inicio):
        raise AppError(400, "La fecha de inicio debe tener formato YYYY-MM-DD.")
    if clean_fin and not parse_iso_date(clean_fin):
        raise AppError(400, "La fecha de fin debe tener formato YYYY-MM-DD.")
    if clean_inicio and clean_fin and clean_inicio > clean_fin:
        raise AppError(400, "La fecha de inicio no puede ser posterior a la fecha de fin.")

    categoria_id = None
    if categoria_id_param and categoria_id_param.strip():
        categoria_id = parse_positive_int(categoria_id_param)
        if not categoria_id:
            raise AppError(400, "La categoría seleccionada no es válida.")

    page = min(parse_positive_int(page_param) or 1, 100)
    page_size = 6
    data = await familia_infantil_repository.get_historial_familiar(
        alumno_id=alumno_id,
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
        categoria_id=categoria_id,
        page=page,
        page_size=page_size,
    )
    total = data["kpis"]["registrosTotales"]
    total_pages = max(1, math.ceil(total / page_size))
    return {
        "kpis": data["kpis"],
        "registros": {
            "total": total,
            "page": min(page, total_pages),
            "pageSize": page_size,
            "totalPages": total_pages,
            "items": data["items"],
        },
    }


async def generar_reporte_hijo(
    user: dict[str, Any], alumno_id_param: str, formato: str = "json"
) -> dict[str, Any] | str:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    reporte = await familia_infantil_repository.get_reporte_familiar_completo(alumno_id)

    clean_fmt = (formato or "json").strip().lower()
    if clean_fmt not in {"json", "csv"}:
        raise AppError(400, "El formato del reporte debe ser json o csv.")

    if clean_fmt == "json":
        return reporte

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Fecha", "Categoria", "Puntaje", "Observacion", "Docente"])
    for reg in reporte["registros"]:
        fecha = reg["fecha_registro"].isoformat() if reg.get("fecha_registro") else ""
        writer.writerow(
            [
                fecha,
                reg.get("categoria_nombre") or "",
                reg.get("puntaje") or "",
                reg.get("observacion") or "",
                reg.get("docente_nombre") or "",
            ]
        )
    return buf.getvalue()


async def get_aventura(user: dict[str, Any], alumno_id_param: str) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    return await familia_infantil_repository.get_aventura_infantil(alumno_id)


async def actualizar_avatar(
    user: dict[str, Any], alumno_id_param: str, payload: AvatarUpdateRequest
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    updated = await familia_infantil_repository.update_avatar_alumno(
        alumno_id, payload.avatarCodigo
    )
    if not updated:
        raise AppError(404, "Alumno no encontrado.")
    return {"alumno": updated}


async def iniciar_mision(
    user: dict[str, Any], alumno_id_param: str, actividad_id_param: str
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    actividad_id = parse_positive_int(actividad_id_param)
    if not actividad_id:
        raise AppError(400, "Identificador de misión inválido.")

    res = await familia_infantil_repository.iniciar_mision_infantil(alumno_id, actividad_id)
    if not res:
        raise AppError(404, "Misión infantil no encontrada o inactiva.")
    return res


async def completar_mision(
    user: dict[str, Any], alumno_id_param: str, actividad_id_param: str
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    actividad_id = parse_positive_int(actividad_id_param)
    if not actividad_id:
        raise AppError(400, "Identificador de misión inválido.")

    res = await familia_infantil_repository.completar_mision_infantil(alumno_id, actividad_id)
    if not res:
        raise AppError(404, "Misión infantil no encontrada o inactiva.")
    return res


async def listar_resultados_juegos(
    user: dict[str, Any], alumno_id_param: str
) -> list[dict[str, Any]]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    return await familia_infantil_repository.list_resultados_juegos(alumno_id)


async def guardar_resultado_juego(
    user: dict[str, Any], alumno_id_param: str, payload: ResultadoJuegoRequest
) -> dict[str, Any]:
    alumno_id = await _ensure_representante_linked(user, alumno_id_param)
    res = await familia_infantil_repository.save_resultado_juego(
        alumno_id=alumno_id,
        juego_codigo=payload.juegoCodigo.strip().upper(),
        parejas_encontradas=payload.parejasEncontradas,
        intentos_totales=payload.intentosTotales,
        estrellas=payload.estrellas,
        completado=payload.completado,
        puntos_otorgados=payload.puntosOtorgados,
    )
    if not res:
        raise AppError(404, "Juego no encontrado o inactivo.")
    return res
