import math
from typing import Any

from psycopg import errors as pg_errors

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.core.utils import parse_positive_int
from app.repositories import admin_docente_repository, docente_repository
from app.schemas.docente import (
    AlumnoCreateRequest,
    AlumnoMatriculaRequest,
    AlumnoUpdateRequest,
    AsignacionCreateRequest,
    AulaPayloadRequest,
    DocenteCreateRequest,
    DocenteUpdateRequest,
    PersonalDeceCreateRequest,
)


def _parse_bool_filter(raw: str | None) -> bool | None:
    if not raw or not raw.strip():
        return None
    val = raw.strip().lower()
    if val in {"true", "1", "activo", "activa", "si"}:
        return True
    if val in {"false", "0", "inactivo", "inactiva", "no"}:
        return False
    return None


def _build_pagination(total: int, page: int | None, page_size: int) -> dict[str, int]:
    if page is None:
        return {
            "total": total,
            "page": 1,
            "pageSize": max(total, 1),
            "totalPages": 1,
        }
    total_pages = max(1, math.ceil(total / page_size))
    return {
        "total": total,
        "page": min(page, total_pages),
        "pageSize": page_size,
        "totalPages": total_pages,
    }


async def list_docentes(
    search: str = "",
    rol: str = "",
    activo_param: str | None = None,
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)
    activo = _parse_bool_filter(activo_param)
    res = await admin_docente_repository.list_docentes(
        search=search.strip()[:100],
        rol=rol.strip().lower(),
        activo=activo,
        page=page,
        page_size=page_size,
    )
    pagination = _build_pagination(res["total"], page, page_size)
    if page is not None and page > pagination["totalPages"] and res["total"] > 0:
        res = await admin_docente_repository.list_docentes(
            search=search.strip()[:100],
            rol=rol.strip().lower(),
            activo=activo,
            page=pagination["totalPages"],
            page_size=page_size,
        )
    return {"docentes": res["items"], "pagination": pagination}


async def create_docente(payload: DocenteCreateRequest) -> dict[str, Any] | None:
    pw_hash = hash_password(payload.password, rounds=12)
    try:
        docente_id = await admin_docente_repository.create_docente(
            correo=payload.correo,
            password_hash=pw_hash,
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            especialidad=payload.especialidad,
            telefono_contacto=payload.telefonoContacto,
            es_administrador=payload.esAdministrador,
            cedula=payload.cedula,
        )
    except pg_errors.UniqueViolation as exc:
        msg = str(exc)
        if "cedula" in msg.lower():
            raise AppError(409, "Ya existe un usuario registrado con esa cédula.") from exc
        raise AppError(409, "Ya existe un usuario registrado con ese correo electrónico.") from exc
    return await admin_docente_repository.find_docente_by_id(docente_id)


async def update_docente(docente_id_param: str, payload: DocenteUpdateRequest) -> dict[str, Any] | None:
    docente_id = parse_positive_int(docente_id_param)
    if not docente_id:
        raise AppError(400, "Identificador de docente inválido.")

    try:
        updated = await admin_docente_repository.update_docente(
            docente_id=docente_id,
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            especialidad=payload.especialidad,
            telefono_contacto=payload.telefonoContacto,
            cedula=payload.cedula,
        )
    except pg_errors.UniqueViolation as exc:
        raise AppError(409, "Ya existe otro usuario registrado con esa cédula.") from exc
    if not updated:
        raise AppError(404, "Docente no encontrado.")
    return await admin_docente_repository.find_docente_by_id(docente_id)


async def toggle_docente_status(
    docente_id_param: str, activo: bool, current_user: dict[str, Any]
) -> dict[str, Any] | None:
    docente_id = parse_positive_int(docente_id_param)
    if not docente_id:
        raise AppError(400, "Identificador de docente inválido.")

    if docente_id == current_user.get("docenteId") and not activo:
        raise AppError(409, "No puedes desactivar tu propia cuenta administradora activa.")

    updated = await admin_docente_repository.set_docente_status(docente_id, activo)
    if not updated:
        raise AppError(404, "Docente no encontrado.")
    return await admin_docente_repository.find_docente_by_id(docente_id)


async def list_aulas(
    search: str = "",
    nivel: str = "",
    curso: str = "",
    paralelo: str = "",
    periodo_lectivo: str = "",
    activa_param: str | None = None,
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)
    activa = _parse_bool_filter(activa_param)
    res = await admin_docente_repository.list_aulas_for_admin(
        search=search.strip()[:100],
        nivel=nivel.strip()[:50],
        curso=curso.strip()[:60],
        paralelo=paralelo.strip()[:10],
        periodo_lectivo=periodo_lectivo.strip()[:30],
        activa=activa,
        page=page,
        page_size=page_size,
    )
    pagination = _build_pagination(res["total"], page, page_size)
    if page is not None and page > pagination["totalPages"] and res["total"] > 0:
        res = await admin_docente_repository.list_aulas_for_admin(
            search=search.strip()[:100],
            nivel=nivel.strip()[:50],
            curso=curso.strip()[:60],
            paralelo=paralelo.strip()[:10],
            periodo_lectivo=periodo_lectivo.strip()[:30],
            activa=activa,
            page=pagination["totalPages"],
            page_size=page_size,
        )
    return {"aulas": res["items"], "pagination": pagination}


async def create_aula(payload: AulaPayloadRequest) -> dict[str, Any] | None:
    try:
        aula_id = await admin_docente_repository.create_aula(
            nombre=payload.nombre,
            nivel=payload.nivel,
            curso=payload.curso,
            paralelo=payload.paralelo,
            periodo_lectivo=payload.periodoLectivo,
            capacidad=payload.capacidad,
        )
    except pg_errors.UniqueViolation as exc:
        msg = str(exc)
        if "curso_paralelo" in msg.lower():
            raise AppError(
                409,
                "Ya existe un aula registrada para ese curso y paralelo en el periodo lectivo.",
            ) from exc
        raise AppError(
            409, "Ya existe un aula con ese código numérico en el periodo lectivo indicado."
        ) from exc
    return await admin_docente_repository.find_aula_by_id(aula_id)


async def update_aula(aula_id_param: str, payload: AulaPayloadRequest) -> dict[str, Any] | None:
    aula_id = parse_positive_int(aula_id_param)
    if not aula_id:
        raise AppError(400, "Identificador de aula inválido.")

    if payload.capacidad is not None:
        activos = await admin_docente_repository.count_active_alumnos_in_aula(aula_id)
        if activos > payload.capacidad:
            raise AppError(
                409,
                f"El aula ya tiene {activos} alumnos matriculados; la capacidad no puede ser menor.",
            )

    try:
        updated = await admin_docente_repository.update_aula(
            aula_id=aula_id,
            nombre=payload.nombre,
            nivel=payload.nivel,
            curso=payload.curso,
            paralelo=payload.paralelo,
            periodo_lectivo=payload.periodoLectivo,
            capacidad=payload.capacidad,
        )
    except pg_errors.UniqueViolation as exc:
        msg = str(exc)
        if "curso_paralelo" in msg.lower():
            raise AppError(
                409,
                "Ya existe un aula registrada para ese curso y paralelo en el periodo lectivo.",
            ) from exc
        raise AppError(
            409, "Ya existe un aula con ese código numérico en el periodo lectivo indicado."
        ) from exc

    if not updated:
        raise AppError(404, "Aula no encontrada.")
    return await admin_docente_repository.find_aula_by_id(aula_id)


async def toggle_aula_status(aula_id_param: str, activa: bool) -> dict[str, Any] | None:
    aula_id = parse_positive_int(aula_id_param)
    if not aula_id:
        raise AppError(400, "Identificador de aula inválido.")

    updated = await admin_docente_repository.set_aula_status(aula_id, activa)
    if not updated:
        raise AppError(404, "Aula no encontrada.")
    return await admin_docente_repository.find_aula_by_id(aula_id)


async def list_asignaciones(
    search: str = "",
    aula_id_param: str | None = None,
    docente_id_param: str | None = None,
    activo_param: str | None = None,
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)
    aula_id = parse_positive_int(aula_id_param) if aula_id_param else None
    docente_id = parse_positive_int(docente_id_param) if docente_id_param else None
    activo = _parse_bool_filter(activo_param)

    res = await admin_docente_repository.list_asignaciones(
        search=search.strip()[:100],
        aula_id=aula_id,
        docente_id=docente_id,
        activo=activo,
        page=page,
        page_size=page_size,
    )
    pagination = _build_pagination(res["total"], page, page_size)
    if page is not None and page > pagination["totalPages"] and res["total"] > 0:
        res = await admin_docente_repository.list_asignaciones(
            search=search.strip()[:100],
            aula_id=aula_id,
            docente_id=docente_id,
            activo=activo,
            page=pagination["totalPages"],
            page_size=page_size,
        )
    return {"asignaciones": res["items"], "pagination": pagination}


async def assign_docente(payload: AsignacionCreateRequest) -> dict[str, Any]:
    docente = await admin_docente_repository.find_docente_by_id(payload.docenteId)
    aula = await admin_docente_repository.find_aula_by_id(payload.aulaId)

    if not docente or not docente.get("docente_activo") or not docente.get("usuario_activo"):
        raise AppError(404, "Docente no encontrado o inactivo.")
    if not aula or not aula.get("activa"):
        raise AppError(404, "Aula no encontrada o inactiva.")

    await admin_docente_repository.assign_docente_to_aula(
        docente_id=payload.docenteId,
        aula_id=payload.aulaId,
        es_titular=payload.esTitular,
    )
    return {
        "docenteId": payload.docenteId,
        "aulaId": payload.aulaId,
        "esTitular": payload.esTitular,
    }


async def toggle_asignacion_status(asignacion_id_param: str, activo: bool) -> dict[str, Any]:
    asignacion_id = parse_positive_int(asignacion_id_param)
    if not asignacion_id:
        raise AppError(400, "Identificador de asignación inválido.")

    updated = await admin_docente_repository.set_asignacion_status(asignacion_id, activo)
    if not updated:
        raise AppError(404, "Asignación no encontrada.")
    return {"id": asignacion_id, "activo": activo}


async def list_alumnos(
    search: str = "",
    aula_id_param: str | None = None,
    nivel: str = "",
    curso: str = "",
    paralelo: str = "",
    activo_param: str | None = None,
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)
    aula_id = parse_positive_int(aula_id_param) if aula_id_param else None
    activo = _parse_bool_filter(activo_param)

    res = await admin_docente_repository.list_alumnos_for_admin(
        search=search.strip()[:100],
        aula_id=aula_id,
        nivel=nivel.strip()[:50],
        curso=curso.strip()[:60],
        paralelo=paralelo.strip()[:10],
        activo=activo,
        page=page,
        page_size=page_size,
    )
    pagination = _build_pagination(res["total"], page, page_size)
    if page is not None and page > pagination["totalPages"] and res["total"] > 0:
        res = await admin_docente_repository.list_alumnos_for_admin(
            search=search.strip()[:100],
            aula_id=aula_id,
            nivel=nivel.strip()[:50],
            curso=curso.strip()[:60],
            paralelo=paralelo.strip()[:10],
            activo=activo,
            page=pagination["totalPages"],
            page_size=page_size,
        )
    return {"alumnos": res["items"], "pagination": pagination}


async def get_catalog_filters() -> dict[str, list[str]]:
    return await admin_docente_repository.list_aulas_catalog_filters()


async def create_alumno(payload: AlumnoCreateRequest) -> dict[str, Any] | None:
    aula_id: int | None = None
    if payload.aulaId is not None and payload.aulaId != "":
        aula_id = parse_positive_int(payload.aulaId)
        if not aula_id:
            raise AppError(400, "Identificador de aula inválido.")

    try:
        alumno_id = await admin_docente_repository.create_alumno_with_optional_matricula(
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            fecha_nacimiento=payload.fechaNacimiento,
            avatar_codigo=payload.avatarCodigo or "menta",
            aula_id=aula_id,
            cedula=payload.cedula,
            genero=payload.genero,
            ciudad=payload.ciudad,
        )
    except pg_errors.UniqueViolation as exc:
        raise AppError(409, "Ya existe un alumno registrado con esa cédula.") from exc
    return await docente_repository.find_alumno_by_id_with_aula(alumno_id)


async def update_alumno(alumno_id_param: str, payload: AlumnoUpdateRequest) -> dict[str, Any] | None:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    try:
        updated = await admin_docente_repository.update_alumno(
            alumno_id=alumno_id,
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            fecha_nacimiento=payload.fechaNacimiento,
            avatar_codigo=payload.avatarCodigo or "menta",
            cedula=payload.cedula,
            genero=payload.genero,
            ciudad=payload.ciudad,
        )
    except pg_errors.UniqueViolation as exc:
        raise AppError(409, "Ya existe otro alumno registrado con esa cédula.") from exc
    if not updated:
        raise AppError(404, "Alumno no encontrado.")
    return await docente_repository.find_alumno_by_id_with_aula(alumno_id)


async def toggle_alumno_status(alumno_id_param: str, activo: bool) -> dict[str, Any] | None:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    updated = await admin_docente_repository.set_alumno_status(alumno_id, activo)
    if not updated:
        raise AppError(404, "Alumno no encontrado.")
    return await docente_repository.find_alumno_by_id_with_aula(alumno_id)


async def matricular_alumno(
    alumno_id_param: str, payload: AlumnoMatriculaRequest
) -> dict[str, Any] | None:
    alumno_id = parse_positive_int(alumno_id_param)
    if not alumno_id:
        raise AppError(400, "Identificador de alumno inválido.")

    if payload.aulaId is None or payload.aulaId == "":
        alumno = await docente_repository.find_alumno_by_id_with_aula(alumno_id)
        if not alumno:
            raise AppError(404, "Alumno no encontrado.")
        await admin_docente_repository.close_active_matricula(alumno_id)
        return await docente_repository.find_alumno_by_id_with_aula(alumno_id)

    aula_id = parse_positive_int(payload.aulaId)
    if not aula_id:
        raise AppError(400, "El identificador de aula no es válido.")

    await admin_docente_repository.matricular_alumno_seguro(alumno_id, aula_id)
    return await docente_repository.find_alumno_by_id_with_aula(alumno_id)


async def list_personal_dece(
    search: str = "",
    activo_param: str | None = None,
    page_param: str | None = None,
    page_size_param: str | None = None,
) -> dict[str, Any]:
    page = min(parse_positive_int(page_param), 500) if page_param else None
    page_size = min(parse_positive_int(page_size_param) or 12, 100)
    activo = _parse_bool_filter(activo_param)
    res = await admin_docente_repository.list_personal_dece(
        search=search.strip()[:100],
        activo=activo,
        page=page,
        page_size=page_size,
    )
    pagination = _build_pagination(res["total"], page, page_size)
    if page is not None and page > pagination["totalPages"] and res["total"] > 0:
        res = await admin_docente_repository.list_personal_dece(
            search=search.strip()[:100],
            activo=activo,
            page=pagination["totalPages"],
            page_size=page_size,
        )
    return {"personalDece": res["items"], "pagination": pagination}


async def create_personal_dece(payload: PersonalDeceCreateRequest) -> dict[str, Any] | None:
    pw_hash = hash_password(payload.password, rounds=12)
    try:
        personal_id = await admin_docente_repository.create_personal_dece(
            correo=payload.correo,
            password_hash=pw_hash,
            nombres=payload.nombres,
            apellidos=payload.apellidos,
            cargo=payload.cargo or "Orientación y Bienestar",
            cedula=payload.cedula,
            telefono_contacto=payload.telefonoContacto,
        )
    except pg_errors.UniqueViolation as exc:
        msg = str(exc)
        if "cedula" in msg.lower():
            raise AppError(409, "Ya existe un usuario registrado con esa cédula.") from exc
        raise AppError(409, "Ya existe un usuario registrado con ese correo electrónico.") from exc
    return await admin_docente_repository.find_personal_dece_by_id(personal_id)


async def toggle_personal_dece_status(
    personal_dece_id_param: str, activo: bool
) -> dict[str, Any] | None:
    personal_id = parse_positive_int(personal_dece_id_param)
    if not personal_id:
        raise AppError(400, "Identificador de personal DECE inválido.")

    updated = await admin_docente_repository.set_personal_dece_status(personal_id, activo)
    if not updated:
        raise AppError(404, "Personal DECE no encontrado.")
    return await admin_docente_repository.find_personal_dece_by_id(personal_id)
