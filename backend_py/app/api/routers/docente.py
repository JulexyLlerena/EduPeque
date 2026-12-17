from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import require_role
from app.core.rate_limit import enforce_code_validation_rate_limit
from app.schemas.common import ok_response
from app.schemas.docente import (
    CodigoGenerarRequest,
    ConductaCreateRequest,
    ConductaIntegralRequest,
    EstadoConductaUpdateRequest,
)
from app.services import docente_service

router = APIRouter(
    prefix="/docente",
    tags=["docente"],
    dependencies=[Depends(require_role("DOCENTE"))],
)


@router.get("/panel")
async def get_panel(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
    search: str = Query(default=""),
    filtro: str = Query(default="todos"),
    curso: str = Query(default=""),
    paralelo: str = Query(default=""),
    page: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_panel_data(
        user=user,
        aula_id_param=aulaId,
        search=search,
        filtro=filtro,
        curso=curso,
        paralelo=paralelo,
        page_param=page,
    )
    return ok_response(data=data)


@router.get("/categorias")
async def get_categorias() -> dict[str, Any]:
    categorias = await docente_service.get_categorias()
    return ok_response(data={"categorias": categorias})


@router.get("/alumnos")
async def get_alumnos_disponibles(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
    allAulas: bool = Query(default=False),
    search: str = Query(default=""),
    curso: str = Query(default=""),
    paralelo: str = Query(default=""),
    page: str | None = Query(default=None),
    pageSize: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.list_alumnos_disponibles(
        user=user,
        aula_id_param=aulaId,
        all_aulas=allAulas,
        search=search,
        curso=curso,
        paralelo=paralelo,
        page_param=page,
        page_size_param=pageSize,
    )
    return ok_response(data=data)


@router.get("/alumnos/{alumnoId}/historial")
async def get_historial_alumno(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    fechaInicio: str | None = Query(default=None),
    fechaFin: str | None = Query(default=None),
    categoriaId: str | None = Query(default=None),
    aulaId: str | None = Query(default=None),
    page: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_historial_alumno(
        user=user,
        alumno_id_param=alumnoId,
        fecha_inicio=fechaInicio,
        fecha_fin=fechaFin,
        categoria_id_param=categoriaId,
        aula_id_param=aulaId,
        page_param=page,
    )
    return ok_response(data=data)


@router.get("/alumnos/{alumnoId}/conducta-reciente")
async def get_conducta_reciente(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
    limit: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_conducta_reciente(
        user=user,
        alumno_id_param=alumnoId,
        aula_id_param=aulaId,
        limit_param=limit,
    )
    return ok_response(data=data)


@router.get("/alumnos/{alumnoId}/estado-conducta")
async def get_estado_conducta(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_estado_conducta_aula(
        user=user, alumno_id_param=alumnoId, aula_id_param=aulaId
    )
    return ok_response(data=data)


@router.put("/alumnos/{alumnoId}/estado-conducta")
async def actualizar_estado_conducta(
    alumnoId: str,
    payload: EstadoConductaUpdateRequest,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    data = await docente_service.actualizar_estado_conducta_aula(
        user=user, alumno_id_param=alumnoId, payload=payload
    )
    msg = (
        "Estado mantenido correctamente para la jornada actual."
        if payload.tipoAccion == "MANTENIDO"
        else "Estado actual de conducta actualizado correctamente."
    )
    return ok_response(data=data, message=msg)


@router.post("/conducta", status_code=201)
async def crear_conducta(
    payload: ConductaCreateRequest,
    response: Response,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    result = await docente_service.crear_registro_conducta(user=user, payload=payload)
    if result.get("duplicado"):
        response.status_code = 200
        return ok_response(
            data=result,
            message="Esta observación ya había sido guardada; se evitó duplicarla.",
        )
    return ok_response(data=result, message="Registro de conducta guardado correctamente.")


@router.post("/conducta/integral", status_code=201)
async def crear_conducta_integral(
    payload: ConductaIntegralRequest,
    response: Response,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    result = await docente_service.crear_evaluacion_integral(user=user, payload=payload)
    if result.get("duplicado"):
        response.status_code = 200
        return ok_response(
            data=result,
            message="Esta evaluación integral ya había sido guardada; se evitó duplicarla.",
        )
    return ok_response(data=result, message="Evaluación integral guardada correctamente.")


@router.get("/seguimiento-acompanamiento")
async def get_seguimiento_acompanamiento(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_seguimiento_acompanamiento(
        user=user, aula_id_param=aulaId
    )
    return ok_response(data=data)


@router.get("/codigos")
async def listar_codigos(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    alumnoId: str | None = Query(default=None),
    search: str = Query(default=""),
    estado: str = Query(default=""),
    page: str | None = Query(default=None),
    pageSize: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.listar_codigos_vinculacion(
        user=user,
        alumno_id_param=alumnoId,
        search=search,
        estado=estado,
        page_param=page,
        page_size_param=pageSize,
    )
    return ok_response(data=data)


@router.post("/codigos", status_code=201)
async def generar_codigo(
    payload: CodigoGenerarRequest,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    data = await docente_service.generar_codigo_vinculacion(user=user, payload=payload)
    return ok_response(data=data, message="Código de vinculación generado correctamente.")


@router.patch("/codigos/{codigoId}/revocar")
async def revocar_codigo(
    codigoId: str,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    data = await docente_service.revocar_codigo_vinculacion(user=user, codigo_id_param=codigoId)
    return ok_response(data=data, message="Código revocado correctamente.")


@router.get(
    "/codigos/validar/{codigo}",
    dependencies=[Depends(enforce_code_validation_rate_limit)],
)
async def validar_codigo(
    codigo: str,
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
) -> dict[str, Any]:
    data = await docente_service.validar_codigo_vinculacion(user=user, codigo_param=codigo)
    return ok_response(data=data)


@router.get("/reportes")
async def get_reportes(
    user: dict[str, Any] = Depends(require_role("DOCENTE")),
    aulaId: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await docente_service.get_reportes(user=user, aula_id_param=aulaId)
    return ok_response(data=data)

