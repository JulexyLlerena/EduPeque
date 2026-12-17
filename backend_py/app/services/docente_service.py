import math
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.exceptions import AppError
from app.core.utils import (
    INVITATION_CODE_REGEX,
    generate_invitation_code,
    parse_iso_date,
    parse_positive_int,
)
from app.repositories import docente_repository
from app.schemas.docente import (
    CodigoGenerarRequest,
    ConductaCreateRequest,
    ConductaIntegralRequest,
    EstadoConductaUpdateRequest,
)


async def ensure_docente_can_access_alumno(user: dict[str, Any], alumno_id: int) -> dict[str, Any]:
    alumno = await docente_repository.find_alumno_by_id_with_aula(alumno_id)
    if not alumno or not alumno.get("activo"):
        raise AppError(404, "Alumno no encontrado o inactivo.")

    if not user.get("esAdministrador"):
        docente_id = user.get("docenteId")
        in_aulas = (
            await docente_repository.is_alumno_in_docente_aulas(int(docente_id), alumno_id)
            if docente_id
            else False
        )
        if not in_aulas:
            raise AppError(
                403, "No tienes permisos para acceder a la información de este alumno."
            )
    return alumno


async def get_panel_data(
    user: dict[str, Any],
    aula_id_param: str | None = None,
    search: str = "",
    filtro: str = "todos",
    curso: str = "",
    paralelo: str = "",
    page_param: str | None = None,
) -> dict[str, Any]:
    docente_id = int(user["docenteId"])
    aulas = await docente_repository.find_aulas_assigned_to_docente(docente_id)

    if not aulas:
        return {
            "aulas": [],
            "aulaActiva": None,
            "kpis": {"alumnosEnAula": 0, "registrosHoy": 0, "enSeguimiento": 0},
            "alumnos": {"total": 0, "page": 1, "pageSize": 6, "totalPages": 1, "items": []},
        }

    is_all_aulas = (aula_id_param or "").strip().lower() == "todas"
    requested_aula_id = None if is_all_aulas else parse_positive_int(aula_id_param)
    aula_activa = None if is_all_aulas else aulas[0]
    if requested_aula_id:
        found = next((item for item in aulas if item["id"] == requested_aula_id), None)
        if not found:
            raise AppError(403, "No tienes acceso al aula seleccionada.")
        aula_activa = found

    clean_search = search.strip()[:100]
    clean_filtro = filtro if filtro in {"todos", "seguimiento", "sin_novedades"} else "todos"
    clean_curso = curso.strip()[:60]
    clean_paralelo = paralelo.strip()[:10]
    page = min(parse_positive_int(page_param) or 1, 100)
    page_size = 6

    all_aula_ids = [int(a["id"]) for a in aulas]
    kpis = (
        await docente_repository.get_multi_aulas_kpis(all_aula_ids)
        if is_all_aulas
        else await docente_repository.get_aula_kpis(aula_activa["id"])
    )
    alumnos_res = await docente_repository.find_alumnos_by_aula(
        aula_id=None if is_all_aulas else aula_activa["id"],
        aula_ids=all_aula_ids if is_all_aulas else None,
        search=clean_search,
        filtro=clean_filtro,
        curso=clean_curso,
        paralelo=clean_paralelo,
        page=page,
        page_size=page_size,
    )

    total_pages = max(1, math.ceil(alumnos_res["total"] / page_size))
    if page > total_pages and alumnos_res["total"] > 0:
        page = total_pages
        alumnos_res = await docente_repository.find_alumnos_by_aula(
            aula_id=None if is_all_aulas else aula_activa["id"],
            aula_ids=all_aula_ids if is_all_aulas else None,
            search=clean_search,
            filtro=clean_filtro,
            curso=clean_curso,
            paralelo=clean_paralelo,
            page=page,
            page_size=page_size,
        )

    return {
        "aulas": aulas,
        "aulaActiva": aula_activa,
        "kpis": kpis,
        "alumnos": {
            "total": alumnos_res["total"],
            "page": page,
            "pageSize": page_size,
            "totalPages": total_pages,
            "items": alumnos_res["items"],
        },
    }


async def get_categorias() -> list[dict[str, Any]]:
    return await docente_repository.list_categorias_activas()


async def list_alumnos_disponibles(
    user: dict[str, Any],
    aula_id_param: str | None = None,
    all_aulas: bool = False,
    search: str = "",
    curso: str = "",
    paralelo: str = "",
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    if user.get("esAdministrador"):
        aulas = await docente_repository.find_all_active_aulas()
    else:
        aulas = await docente_repository.find_aulas_assigned_to_docente(int(user["docenteId"]))

    if not aulas:
        return {
            "aulas": [],
            "alumnos": [],
            "pagination": {"total": 0, "page": 1, "pageSize": 20, "totalPages": 1},
        }

    clean_search = search.strip()[:100]
    clean_curso = curso.strip()[:60]
    clean_paralelo = paralelo.strip()[:10]
    page = min(parse_positive_int(page_param) or 1, 500)
    default_size = 12 if (all_aulas or page_param or clean_search) else 100
    page_size = min(parse_positive_int(page_size_param) or default_size, 100)

    target_aula_id: int | None = None
    if all_aulas and not (aula_id_param and aula_id_param.strip()):
        alumnos_res = await docente_repository.find_alumnos_by_aula(
            aula_id=None,
            aula_ids=[int(a["id"]) for a in aulas],
            search=clean_search,
            curso=clean_curso,
            paralelo=clean_paralelo,
            page=page,
            page_size=page_size,
        )
    else:
        target_aula_id = aulas[0]["id"]
        if aula_id_param and aula_id_param.strip():
            parsed_id = parse_positive_int(aula_id_param)
            if not parsed_id:
                raise AppError(400, "Identificador de aula inválido.")
            if not any(a["id"] == parsed_id for a in aulas):
                raise AppError(403, "No tienes acceso al aula solicitada.")
            target_aula_id = parsed_id

        alumnos_res = await docente_repository.find_alumnos_by_aula(
            aula_id=target_aula_id,
            search=clean_search,
            curso=clean_curso,
            paralelo=clean_paralelo,
            page=page,
            page_size=page_size,
        )

    total = alumnos_res["total"]
    total_pages = max(1, math.ceil(total / page_size))
    if page > total_pages and total > 0:
        page = total_pages
        alumnos_res = await docente_repository.find_alumnos_by_aula(
            aula_id=target_aula_id,
            aula_ids=None if target_aula_id is not None else [int(a["id"]) for a in aulas],
            search=clean_search,
            curso=clean_curso,
            paralelo=clean_paralelo,
            page=page,
            page_size=page_size,
        )

    return {
        "aulas": aulas,
        "aulaId": target_aula_id,
        "alumnos": alumnos_res["items"],
        "pagination": {
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": total_pages,
        },
    }


async def ensure_docente_can_access_aula(user: dict[str, Any], aula_id: int) -> None:
    if user.get("esAdministrador"):
        return
    docente_id = user.get("docenteId")
    assigned = (
        await docente_repository.is_docente_assigned_to_aula(int(docente_id), aula_id)
        if docente_id
        else False
    )
    if not assigned:
        raise AppError(403, "No tienes acceso al aula seleccionada.")


async def crear_registro_conducta(
    user: dict[str, Any], payload: ConductaCreateRequest
) -> dict[str, Any]:
    categorias = await docente_repository.list_categorias_activas()
    if not any(cat["id"] == payload.categoriaId for cat in categorias):
        raise AppError(400, "La categoría seleccionada no existe o no está activa.")

    alumno = await ensure_docente_can_access_alumno(user, payload.alumnoId)
    target_aula_id = payload.aulaId or alumno.get("aula_id")
    if not target_aula_id:
        raise AppError(409, "El alumno no tiene una matrícula activa en un aula.")

    if payload.aulaId is not None:
        await ensure_docente_can_access_aula(user, payload.aulaId)
        if alumno.get("aula_id") != payload.aulaId:
            has_active = await docente_repository.has_matricula_in_aula(
                payload.alumnoId, payload.aulaId, only_active=True
            )
            if not has_active:
                raise AppError(
                    409,
                    "El alumno no tiene una matrícula activa en el aula seleccionada.",
                )

    created = await docente_repository.create_registro_conducta_via_sp(
        alumno_id=payload.alumnoId,
        aula_id=int(target_aula_id),
        docente_id=int(user["docenteId"]),
        categoria_id=payload.categoriaId,
        puntaje=payload.puntaje,
        observacion=payload.observacion,
        requiere_seguimiento_dece=payload.requiereSeguimientoDece,
        idempotency_key=payload.idempotencyKey,
    )
    return {
        "id": created["id"],
        "alumnoId": payload.alumnoId,
        "aulaId": int(target_aula_id),
        "fechaRegistro": created["fechaRegistro"],
        "duplicado": created["duplicado"],
        "seguimientoId": created["seguimientoId"],
        "sesionEvaluacionId": created["sesionEvaluacionId"],
    }


async def crear_evaluacion_integral(
    user: dict[str, Any], payload: ConductaIntegralRequest
) -> dict[str, Any]:
    categorias = await docente_repository.list_categorias_activas()
    active_cats = {int(cat["id"]): cat["nombre"] for cat in categorias}
    for item in payload.evaluaciones:
        if item.categoriaId not in active_cats:
            raise AppError(400, "Una de las categorías seleccionadas no existe o no está activa.")

    alumno = await ensure_docente_can_access_alumno(user, payload.alumnoId)
    target_aula_id = payload.aulaId or alumno.get("aula_id")
    if not target_aula_id:
        raise AppError(409, "El alumno no tiene una matrícula activa en un aula.")

    if payload.aulaId is not None:
        await ensure_docente_can_access_aula(user, payload.aulaId)
        if alumno.get("aula_id") != payload.aulaId:
            has_active = await docente_repository.has_matricula_in_aula(
                payload.alumnoId, payload.aulaId, only_active=True
            )
            if not has_active:
                raise AppError(
                    409,
                    "El alumno no tiene una matrícula activa en el aula seleccionada.",
                )

    result = await docente_repository.create_evaluacion_integral_via_sp(
        alumno_id=payload.alumnoId,
        aula_id=int(target_aula_id),
        docente_id=int(user["docenteId"]),
        evaluaciones=[item.model_dump() for item in payload.evaluaciones],
        idempotency_key=payload.idempotencyKey,
    )
    for reg in result["registros"]:
        reg.setdefault("categoriaNombre", active_cats.get(reg["categoriaId"]))

    return {
        "alumnoId": payload.alumnoId,
        "aulaId": int(target_aula_id),
        "sesionEvaluacionId": result["sesionEvaluacionId"],
        "fechaRegistro": result["fechaRegistro"],
        "duplicado": result["duplicado"],
        "registros": result["registros"],
    }


async def get_conducta_reciente(
    user: dict[str, Any],
    alumno_id_param: str,
    aula_id_param: str | None = None,
    limit_param: str | None = None,
) -> dict[str, Any]:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    alumno = await ensure_docente_can_access_alumno(user, alumno_id)
    aula_id: int | None = None
    if aula_id_param and aula_id_param.strip():
        aula_id = parse_positive_int(aula_id_param)
        if not aula_id:
            raise AppError(400, "Identificador de aula inválido.")
        await ensure_docente_can_access_aula(user, aula_id)
    elif alumno.get("aula_id"):
        aula_id = int(alumno["aula_id"])

    limit = min(parse_positive_int(limit_param) or 8, 25)
    registros = await docente_repository.get_conducta_reciente_alumno(
        alumno_id=alumno_id, aula_id=aula_id, limit=limit
    )
    return {"alumnoId": alumno_id, "aulaId": aula_id, "registros": registros}


async def get_estado_conducta_aula(
    user: dict[str, Any],
    alumno_id_param: str,
    aula_id_param: str | None = None,
) -> dict[str, Any]:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    alumno = await docente_repository.find_alumno_by_id_with_aula(alumno_id)
    if not alumno or not alumno.get("activo"):
        raise AppError(404, "Alumno no encontrado o inactivo.")

    target_aula_id: int | None = None
    if aula_id_param and aula_id_param.strip():
        target_aula_id = parse_positive_int(aula_id_param)
        if not target_aula_id:
            raise AppError(400, "Identificador de aula inválido.")
        await ensure_docente_can_access_aula(user, target_aula_id)
        if not await docente_repository.has_matricula_in_aula(alumno_id, target_aula_id):
            raise AppError(403, "El alumno no pertenece al aula seleccionada.")
    else:
        await ensure_docente_can_access_alumno(user, alumno_id)
        if not alumno.get("aula_id"):
            raise AppError(409, "El alumno no tiene una matrícula activa en un aula.")
        target_aula_id = int(alumno["aula_id"])

    data = await docente_repository.get_estado_conducta_aula_and_historial(
        alumno_id=alumno_id, aula_id=target_aula_id
    )
    return {"alumnoId": alumno_id, "aulaId": target_aula_id, **data}


async def actualizar_estado_conducta_aula(
    user: dict[str, Any],
    alumno_id_param: str,
    payload: EstadoConductaUpdateRequest,
) -> dict[str, Any]:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    alumno = await docente_repository.find_alumno_by_id_with_aula(alumno_id)
    if not alumno or not alumno.get("activo"):
        raise AppError(404, "Alumno no encontrado o inactivo.")

    if payload.tipoAccion == "ACTUALIZADO" and not payload.estadoConducta:
        raise AppError(400, "Debes seleccionar el nuevo estado de conducta.")

    target_aula_id = payload.aulaId or alumno.get("aula_id")
    if not target_aula_id:
        raise AppError(409, "El alumno no tiene un aula asociada para registrar el estado.")

    if payload.aulaId is not None:
        await ensure_docente_can_access_aula(user, payload.aulaId)
        if not await docente_repository.has_matricula_in_aula(alumno_id, payload.aulaId):
            raise AppError(403, "El alumno no pertenece al aula seleccionada.")
    else:
        await ensure_docente_can_access_alumno(user, alumno_id)

    await docente_repository.update_estado_conducta_aula_via_sp(
        alumno_id=alumno_id,
        aula_id=int(target_aula_id),
        docente_id=int(user["docenteId"]),
        estado_actual=payload.estadoConducta,
        motivo=payload.motivo,
        tipo_accion=payload.tipoAccion,
    )
    updated = await docente_repository.get_estado_conducta_aula_and_historial(
        alumno_id=alumno_id, aula_id=int(target_aula_id)
    )
    return {
        "alumnoId": alumno_id,
        "aulaId": int(target_aula_id),
        "tipoAccion": payload.tipoAccion,
        **updated,
    }


async def get_seguimiento_acompanamiento(
    user: dict[str, Any], aula_id_param: str | None = None
) -> dict[str, Any]:
    if user.get("esAdministrador"):
        aulas = await docente_repository.find_all_active_aulas()
    else:
        aulas = await docente_repository.find_aulas_assigned_to_docente(int(user["docenteId"]))

    if not aulas:
        return {
            "aulaId": None,
            "acompanamiento": [],
            "seguimientoDiario": {
                "totalAlumnos": 0,
                "pendientesRevisionHoy": 0,
                "conNuevasObservacionesHoy": 0,
                "estadoMantenidoHoy": 0,
                "estadoActualizadoHoy": 0,
            },
        }

    target_aula_id = int(aulas[0]["id"])
    if aula_id_param and aula_id_param.strip():
        parsed = parse_positive_int(aula_id_param)
        if not parsed:
            raise AppError(400, "Identificador de aula inválido.")
        if not any(int(a["id"]) == parsed for a in aulas):
            raise AppError(403, "No tienes acceso al aula solicitada.")
        target_aula_id = parsed

    data = await docente_repository.get_seguimiento_acompanamiento_aula(target_aula_id)
    return {"aulaId": target_aula_id, **data}


async def get_historial_alumno(
    user: dict[str, Any],
    alumno_id_param: str,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id_param: str | None = None,
    aula_id_param: str | None = None,
    page_param: str | None = None,
) -> dict[str, Any]:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    alumno = await ensure_docente_can_access_alumno(user, alumno_id)

    clean_inicio = fecha_inicio.strip() if fecha_inicio and fecha_inicio.strip() else None
    clean_fin = fecha_fin.strip() if fecha_fin and fecha_fin.strip() else None
    categoria_id = None
    aula_id = None

    if clean_inicio and not parse_iso_date(clean_inicio):
        raise AppError(400, "La fecha de inicio debe tener formato YYYY-MM-DD.")
    if clean_fin and not parse_iso_date(clean_fin):
        raise AppError(400, "La fecha de fin debe tener formato YYYY-MM-DD.")
    if clean_inicio and clean_fin and clean_inicio > clean_fin:
        raise AppError(400, "La fecha de inicio no puede ser posterior a la fecha de fin.")

    if categoria_id_param and categoria_id_param.strip():
        categoria_id = parse_positive_int(categoria_id_param)
        if not categoria_id:
            raise AppError(400, "La categoría seleccionada no es válida.")

    if aula_id_param and aula_id_param.strip():
        aula_id = parse_positive_int(aula_id_param)
        if not aula_id:
            raise AppError(400, "El aula seleccionada no es válida.")
        await ensure_docente_can_access_aula(user, aula_id)

    page = min(parse_positive_int(page_param) or 1, 100)
    page_size = 4

    historial = await docente_repository.get_historial_alumno(
        alumno_id=alumno_id,
        fecha_inicio=clean_inicio,
        fecha_fin=clean_fin,
        categoria_id=categoria_id,
        aula_id=aula_id,
        page=page,
        page_size=page_size,
    )

    total_reg = historial["kpis"]["registrosTotales"]
    total_pages = max(1, math.ceil(total_reg / page_size))
    safe_page = page
    if safe_page > total_pages and total_reg > 0:
        safe_page = total_pages
        historial = await docente_repository.get_historial_alumno(
            alumno_id=alumno_id,
            fecha_inicio=clean_inicio,
            fecha_fin=clean_fin,
            categoria_id=categoria_id,
            aula_id=aula_id,
            page=safe_page,
            page_size=page_size,
        )

    return {
        "alumno": alumno,
        "kpis": historial["kpis"],
        "registros": {
            "total": total_reg,
            "page": safe_page,
            "pageSize": page_size,
            "totalPages": total_pages,
            "items": historial["items"],
        },
    }


async def generar_codigo_vinculacion(
    user: dict[str, Any], payload: CodigoGenerarRequest
) -> dict[str, Any]:
    alumno = await ensure_docente_can_access_alumno(user, payload.alumnoId)

    codigo = None
    for _ in range(10):
        candidate = generate_invitation_code()
        if not await docente_repository.exists_by_code(candidate):
            codigo = candidate
            break

    if not codigo:
        raise AppError(500, "No fue posible generar un código único. Intenta nuevamente.")

    fecha_expiracion = datetime.now(UTC) + timedelta(days=payload.diasVigencia)
    codigo_id = await docente_repository.create_invitation_code(
        codigo=codigo,
        alumno_id=payload.alumnoId,
        docente_id=int(user["docenteId"]),
        fecha_expiracion=fecha_expiracion,
    )

    return {
        "id": codigo_id,
        "codigo": codigo,
        "alumnoId": payload.alumnoId,
        "alumnoNombre": f"{alumno['nombres']} {alumno['apellidos']}",
        "estado": "ACTIVO",
        "fechaExpiracion": fecha_expiracion,
    }


async def listar_codigos_vinculacion(
    user: dict[str, Any],
    alumno_id_param: str | None = None,
    search: str = "",
    estado: str = "",
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    alumno_id = None
    if alumno_id_param and alumno_id_param.strip():
        alumno_id = parse_positive_int(alumno_id_param)
        if not alumno_id:
            raise AppError(400, "Identificador de alumno inválido.")
        await ensure_docente_can_access_alumno(user, alumno_id)

    clean_estado = estado.strip().upper()
    if clean_estado and clean_estado not in {"ACTIVO", "USADO", "VENCIDO", "REVOCADO"}:
        raise AppError(400, "El estado de código seleccionado no es válido.")

    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)

    res = await docente_repository.list_codes_for_docente(
        docente_id=int(user["docenteId"]),
        es_administrador=bool(user.get("esAdministrador")),
        alumno_id=alumno_id,
        search=search.strip()[:100],
        estado=clean_estado,
        page=page,
        page_size=page_size,
    )
    total = res["total"]
    total_pages = 1 if page is None else max(1, math.ceil(total / page_size))
    safe_page = 1 if page is None else min(page, total_pages)
    if page is not None and page > total_pages and total > 0:
        res = await docente_repository.list_codes_for_docente(
            docente_id=int(user["docenteId"]),
            es_administrador=bool(user.get("esAdministrador")),
            alumno_id=alumno_id,
            search=search.strip()[:100],
            estado=clean_estado,
            page=safe_page,
            page_size=page_size,
        )
    return {
        "codigos": res["items"],
        "pagination": {
            "total": total,
            "page": safe_page,
            "pageSize": page_size if page is not None else max(total, 1),
            "totalPages": total_pages,
        },
    }


async def revocar_codigo_vinculacion(user: dict[str, Any], codigo_id_param: str) -> dict[str, Any]:
    codigo_id = parse_positive_int(codigo_id_param)
    if not codigo_id:
        raise AppError(400, "Identificador de código inválido.")

    record = await docente_repository.find_code_by_id(codigo_id)
    if not record:
        raise AppError(404, "Código de invitación no encontrado.")

    await ensure_docente_can_access_alumno(user, int(record["alumno_id"]))

    if record["estado"] != "ACTIVO":
        raise AppError(409, "Solo se pueden revocar códigos que estén activos.")

    updated = await docente_repository.revoke_code(codigo_id)
    if not updated:
        raise AppError(409, "No fue posible revocar el código.")

    return {"id": codigo_id, "estado": "REVOCADO"}


async def validar_codigo_vinculacion(user: dict[str, Any], codigo_param: str) -> dict[str, Any]:
    codigo = codigo_param.strip().upper()
    if not INVITATION_CODE_REGEX.match(codigo):
        raise AppError(400, "El código debe tener exactamente 8 caracteres alfanuméricos.")

    record = await docente_repository.find_code_by_code(codigo)
    if not record:
        raise AppError(404, "El código no es válido o no existe.")

    # Corrección de auditoría: impedir que un docente valide códigos de alumnos de aulas ajenas
    await ensure_docente_can_access_alumno(user, int(record["alumno_id"]))

    if record["estado"] == "USADO":
        raise AppError(409, "Este código ya fue utilizado.")
    if record["estado"] == "REVOCADO":
        raise AppError(409, "Este código fue revocado por el docente.")
    if record["estado"] == "VENCIDO" or record["fecha_expiracion"] < datetime.now(UTC):
        raise AppError(409, "El código ha vencido. Solicita una nueva invitación al docente.")

    return {
        "valido": True,
        "codigo": record["codigo"],
        "estado": record["estado"],
        "alumnoId": record["alumno_id"],
        "alumnoNombre": f"{record['alumno_nombres']} {record['alumno_apellidos']}",
        "fechaExpiracion": record["fecha_expiracion"],
    }


async def get_reportes(
    user: dict[str, Any], aula_id_param: str | None = None
) -> dict[str, Any]:
    aula_id = None
    if aula_id_param and aula_id_param.strip():
        aula_id = parse_positive_int(aula_id_param)
        if not aula_id:
            raise AppError(400, "Identificador de aula inválido.")
        if not user.get("esAdministrador"):
            aulas = await docente_repository.find_aulas_assigned_to_docente(
                int(user["docenteId"])
            )
            if not any(a["id"] == aula_id for a in aulas):
                raise AppError(403, "No tienes permisos sobre el aula solicitada.")

    return await docente_repository.get_reportes_docente(
        docente_id=int(user["docenteId"]),
        es_administrador=bool(user.get("esAdministrador")),
        aula_id=aula_id,
    )

