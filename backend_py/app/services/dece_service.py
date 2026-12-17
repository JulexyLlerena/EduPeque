import math
from typing import Any

from app.core.exceptions import AppError
from app.core.utils import parse_positive_int
from app.repositories import dece_repository
from app.schemas.dece import ESTADOS_SEGUIMIENTO, DeceEstadoUpdateRequest, DeceObservacionCreateRequest

# Reglas de transición entre estados de seguimiento DECE
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "PENDIENTE_REVISION": {"PENDIENTE_REVISION", "EN_ACOMPANAMIENTO", "CERRADO"},
    "EN_ACOMPANAMIENTO": {"PENDIENTE_REVISION", "EN_ACOMPANAMIENTO", "CERRADO"},
    "CERRADO": {"CERRADO", "EN_ACOMPANAMIENTO"},
}


async def get_panel_seguimiento(
    aula_id_param: str | None = None,
    estado_param: str | None = None,
    search: str = "",
    curso: str = "",
    paralelo: str = "",
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    aula_id = None
    if aula_id_param and aula_id_param.strip():
        aula_id = parse_positive_int(aula_id_param)
        if not aula_id:
            raise AppError(400, "Identificador de aula inválido.")

    estado = None
    if estado_param and estado_param.strip():
        estado = estado_param.strip().upper()
        if estado not in ESTADOS_SEGUIMIENTO:
            raise AppError(400, "El estado de seguimiento seleccionado no es válido.")

    clean_search = search.strip()[:100]
    clean_curso = curso.strip()[:60]
    clean_paralelo = paralelo.strip()[:10]
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 10, 100)

    kpis = await dece_repository.get_kpis()
    aulas = await dece_repository.list_aulas_activas()
    casos_res = await dece_repository.list_casos(
        aula_id=aula_id,
        estado=estado,
        search=clean_search,
        curso=clean_curso,
        paralelo=clean_paralelo,
        page=page,
        page_size=page_size,
    )
    total = casos_res["total"]
    total_pages = 1 if page is None else max(1, math.ceil(total / page_size))
    safe_page = 1 if page is None else min(page, total_pages)
    if page is not None and page > total_pages and total > 0:
        casos_res = await dece_repository.list_casos(
            aula_id=aula_id,
            estado=estado,
            search=clean_search,
            curso=clean_curso,
            paralelo=clean_paralelo,
            page=safe_page,
            page_size=page_size,
        )

    return {
        "kpis": kpis,
        "aulas": aulas,
        "casos": casos_res["items"],
        "pagination": {
            "total": total,
            "page": safe_page,
            "pageSize": page_size if page is not None else max(total, 1),
            "totalPages": total_pages,
        },
    }


async def get_detalle_caso(seguimiento_id_param: str) -> dict[str, Any]:
    seguimiento_id = parse_positive_int(seguimiento_id_param)
    if not seguimiento_id:
        raise AppError(400, "Identificador de seguimiento inválido.")

    caso = await dece_repository.find_caso_by_id(seguimiento_id)
    if not caso:
        raise AppError(404, "Caso de seguimiento no encontrado.")

    observaciones = await dece_repository.list_observaciones_by_seguimiento(seguimiento_id)
    return {"caso": caso, "observaciones": observaciones}


async def cambiar_estado_caso(
    seguimiento_id_param: str, payload: DeceEstadoUpdateRequest
) -> dict[str, Any]:
    seguimiento_id = parse_positive_int(seguimiento_id_param)
    if not seguimiento_id:
        raise AppError(400, "Identificador de seguimiento inválido.")

    caso = await dece_repository.find_caso_by_id(seguimiento_id)
    if not caso:
        raise AppError(404, "Caso de seguimiento no encontrado.")

    estado_actual = caso["estado"]
    permitidos = ALLOWED_TRANSITIONS.get(estado_actual, set())
    if payload.estado not in permitidos:
        raise AppError(
            409,
            "Un caso cerrado solo puede reabrirse al estado EN_ACOMPANAMIENTO.",
        )

    await dece_repository.update_estado_caso(seguimiento_id, payload.estado)
    return {"id": seguimiento_id, "estado": payload.estado}


async def agregar_observacion(
    user: dict[str, Any],
    seguimiento_id_param: str,
    payload: DeceObservacionCreateRequest,
) -> dict[str, Any]:
    seguimiento_id = parse_positive_int(seguimiento_id_param)
    if not seguimiento_id:
        raise AppError(400, "Identificador de seguimiento inválido.")

    caso = await dece_repository.find_caso_by_id(seguimiento_id)
    if not caso:
        raise AppError(404, "Caso de seguimiento no encontrado.")

    if caso["estado"] == "CERRADO":
        raise AppError(
            409,
            "No se pueden agregar observaciones a un caso cerrado; "
            "reábrelo primero a EN_ACOMPANAMIENTO.",
        )

    personal_dece_id = user.get("personalDeceId")
    if not personal_dece_id:
        perfil = await dece_repository.find_personal_dece_by_usuario_id(int(user["id"]))
        if not perfil:
            raise AppError(403, "Tu cuenta no tiene un perfil activo en el equipo DECE.")
        personal_dece_id = perfil["id"]

    observacion_id = await dece_repository.create_observacion(
        seguimiento_id=seguimiento_id,
        personal_dece_id=int(personal_dece_id),
        nota_interna=payload.notaInterna,
        proximo_paso=payload.proximoPaso,
    )

    # El trigger trg_observacion_dece_auto_acompanamiento avanza PENDIENTE_REVISION -> EN_ACOMPANAMIENTO
    caso_actualizado = await dece_repository.find_caso_by_id(seguimiento_id)
    return {
        "id": observacion_id,
        "seguimientoId": seguimiento_id,
        "notaInterna": payload.notaInterna,
        "proximoPaso": payload.proximoPaso,
        "estado": caso_actualizado["estado"] if caso_actualizado else caso["estado"],
    }


async def get_reportes(periodo_lectivo: str | None = None) -> list[dict[str, Any]]:
    clean_periodo = periodo_lectivo.strip()[:30] if periodo_lectivo and periodo_lectivo.strip() else None
    return await dece_repository.get_consolidado_por_aula(clean_periodo)


async def get_historial_alumno_caso(
    seguimiento_id_param: str,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id_param: str | None = None,
    page_param: str | None = None,
) -> dict[str, Any]:
    from app.core.utils import parse_iso_date
    from app.repositories import docente_repository

    seguimiento_id = parse_positive_int(seguimiento_id_param)
    if not seguimiento_id:
        raise AppError(400, "Identificador de seguimiento inválido.")

    caso = await dece_repository.find_caso_by_id(seguimiento_id)
    if not caso:
        raise AppError(404, "Caso de seguimiento no encontrado.")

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
    historial = await docente_repository.get_historial_alumno(
        alumno_id=int(caso["alumno_id"]),
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
        categoria_id=categoria_id,
        page=page,
        page_size=page_size,
    )
    total = historial["kpis"]["registrosTotales"]
    total_pages = max(1, (total + page_size - 1) // page_size)
    return {
        "caso": caso,
        "kpis": historial["kpis"],
        "registros": {
            "total": total,
            "page": min(page, total_pages),
            "pageSize": page_size,
            "totalPages": total_pages,
            "items": historial["items"],
        },
    }

