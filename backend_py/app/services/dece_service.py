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


def _parse_date_range(
    fecha_inicio: str | None, fecha_fin: str | None
) -> tuple[str | None, str | None]:
    from app.core.utils import parse_iso_date

    clean_inicio = fecha_inicio.strip() if fecha_inicio and fecha_inicio.strip() else None
    clean_fin = fecha_fin.strip() if fecha_fin and fecha_fin.strip() else None
    if clean_inicio and not parse_iso_date(clean_inicio):
        raise AppError(400, "La fecha de inicio debe tener formato YYYY-MM-DD.")
    if clean_fin and not parse_iso_date(clean_fin):
        raise AppError(400, "La fecha de fin debe tener formato YYYY-MM-DD.")
    if clean_inicio and clean_fin and clean_inicio > clean_fin:
        raise AppError(400, "La fecha de inicio no puede ser posterior a la fecha de fin.")
    return clean_inicio, clean_fin


def _parse_optional_positive_id(raw_value: str | None, error_message: str) -> int | None:
    if raw_value is None or not raw_value.strip():
        return None
    parsed = parse_positive_int(raw_value)
    if not parsed:
        raise AppError(400, error_message)
    return parsed


def _parse_optional_bool_flag(raw_value: str | None) -> bool:
    if raw_value is None or not raw_value.strip():
        return False
    normalized = raw_value.strip().lower()
    if normalized in {"true", "1"}:
        return True
    if normalized in {"false", "0"}:
        return False
    raise AppError(400, "El filtro soloConProximoPaso debe ser booleano (true o false).")


async def get_historial_alumno_caso(
    seguimiento_id_param: str,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id_param: str | None = None,
    page_param: str | None = None,
) -> dict[str, Any]:
    from app.repositories import docente_repository

    seguimiento_id = parse_positive_int(seguimiento_id_param)
    if not seguimiento_id:
        raise AppError(400, "Identificador de seguimiento inválido.")

    caso = await dece_repository.find_caso_by_id(seguimiento_id)
    if not caso:
        raise AppError(404, "Caso de seguimiento no encontrado.")

    clean_inicio, clean_fin = _parse_date_range(fecha_inicio, fecha_fin)

    categoria_id = _parse_optional_positive_id(
        categoria_id_param, "La categoría seleccionada no es válida."
    )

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


async def get_panel_observaciones(
    page_param: str | None = None,
    page_size_param: str | None = None,
    search: str = "",
    aula_id_param: str | None = None,
    estado_param: str | None = None,
    personal_dece_id_param: str | None = None,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    solo_con_proximo_paso_param: str | None = None,
) -> dict[str, Any]:
    aula_id = _parse_optional_positive_id(aula_id_param, "Identificador de aula inválido.")
    personal_dece_id = _parse_optional_positive_id(
        personal_dece_id_param, "Identificador de orientador inválido."
    )

    estado = None
    if estado_param and estado_param.strip():
        estado = estado_param.strip().upper()
        if estado not in ESTADOS_SEGUIMIENTO:
            raise AppError(400, "El estado de seguimiento seleccionado no es válido.")

    clean_inicio, clean_fin = _parse_date_range(fecha_inicio, fecha_fin)
    solo_con_proximo_paso = _parse_optional_bool_flag(solo_con_proximo_paso_param)

    page = _parse_optional_positive_id(page_param, "El número de página debe ser un entero positivo.")
    page_size = _parse_optional_positive_id(
        page_size_param, "El tamaño de página debe ser un entero positivo."
    )
    safe_page = min(page or 1, 200)
    safe_page_size = min(page_size or 8, 50)
    clean_search = search.strip()[:100]

    kpis = await dece_repository.get_observaciones_kpis()
    aulas = await dece_repository.list_aulas_basicas()
    orientadores = await dece_repository.list_personal_dece_activo()
    casos_abiertos = await dece_repository.list_casos_abiertos()
    observaciones = await dece_repository.list_observaciones_panel(
        aula_id=aula_id,
        estado=estado,
        personal_dece_id=personal_dece_id,
        search=clean_search,
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
        solo_con_proximo_paso=solo_con_proximo_paso,
        page=safe_page,
        page_size=safe_page_size,
    )

    return {
        "kpis": kpis,
        "aulas": aulas,
        "orientadores": orientadores,
        "casosAbiertos": casos_abiertos,
        "observaciones": observaciones,
    }


async def get_resumen_reportes(
    periodo_lectivo: str | None = None,
    nivel: str | None = None,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
) -> dict[str, Any]:
    clean_periodo = (
        periodo_lectivo.strip()[:30] if periodo_lectivo and periodo_lectivo.strip() else None
    )
    clean_nivel = nivel.strip()[:50] if nivel and nivel.strip() else None
    clean_inicio, clean_fin = _parse_date_range(fecha_inicio, fecha_fin)

    catalogos = await dece_repository.list_reportes_catalogos()
    aula_y_resumen = await dece_repository.get_reportes_por_aula_and_kpis(
        periodo_lectivo=clean_periodo,
        nivel=clean_nivel,
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
    )
    detalle = await dece_repository.get_reportes_por_categoria_and_orientador(
        periodo_lectivo=clean_periodo,
        nivel=clean_nivel,
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
    )

    return {
        "filtros": {
            "periodoLectivo": clean_periodo,
            "nivel": clean_nivel,
            "fechaInicio": clean_inicio,
            "fechaFin": clean_fin,
        },
        "catalogos": catalogos,
        "kpis": aula_y_resumen["kpis"],
        "porAula": aula_y_resumen["porAula"],
        "porCategoria": detalle["porCategoria"],
        "porOrientador": detalle["porOrientador"],
        "casosPrioritarios": detalle["casosPrioritarios"],
    }

