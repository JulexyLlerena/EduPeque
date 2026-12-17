from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_role
from app.schemas.common import ok_response
from app.schemas.dece import DeceEstadoUpdateRequest, DeceObservacionCreateRequest
from app.services import dece_service

router = APIRouter(
    prefix="/dece",
    tags=["dece"],
    dependencies=[Depends(require_role("DECE"))],
)


@router.get("/panel")
async def get_panel(
    aulaId: str | None = Query(default=None),
    estado: str | None = Query(default=None),
    search: str = Query(default=""),
    curso: str = Query(default=""),
    paralelo: str = Query(default=""),
    page: str | None = Query(default=None),
    pageSize: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await dece_service.get_panel_seguimiento(
        aula_id_param=aulaId,
        estado_param=estado,
        search=search,
        curso=curso,
        paralelo=paralelo,
        page_param=page,
        page_size_param=pageSize,
    )
    return ok_response(data=data)


@router.get("/casos/{seguimientoId}")
async def get_caso_detalle(seguimientoId: str) -> dict[str, Any]:
    data = await dece_service.get_detalle_caso(seguimientoId)
    return ok_response(data=data)


@router.patch("/casos/{seguimientoId}/estado")
async def actualizar_estado(
    seguimientoId: str, payload: DeceEstadoUpdateRequest
) -> dict[str, Any]:
    data = await dece_service.cambiar_estado_caso(seguimientoId, payload)
    return ok_response(data=data, message="Estado del caso actualizado correctamente.")


@router.post("/casos/{seguimientoId}/observaciones", status_code=201)
async def crear_observacion(
    seguimientoId: str,
    payload: DeceObservacionCreateRequest,
    user: dict[str, Any] = Depends(require_role("DECE")),
) -> dict[str, Any]:
    data = await dece_service.agregar_observacion(user, seguimientoId, payload)
    return ok_response(data=data, message="Observación interna registrada correctamente.")


@router.get("/observaciones")
async def get_observaciones_panel(
    page: str | None = Query(default=None),
    pageSize: str | None = Query(default=None),
    search: str = Query(default=""),
    aulaId: str | None = Query(default=None),
    estado: str | None = Query(default=None),
    personalDeceId: str | None = Query(default=None),
    fechaInicio: str | None = Query(default=None),
    fechaFin: str | None = Query(default=None),
    soloConProximoPaso: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await dece_service.get_panel_observaciones(
        page_param=page,
        page_size_param=pageSize,
        search=search,
        aula_id_param=aulaId,
        estado_param=estado,
        personal_dece_id_param=personalDeceId,
        fecha_inicio=fechaInicio,
        fecha_fin=fechaFin,
        solo_con_proximo_paso_param=soloConProximoPaso,
    )
    return ok_response(data=data)


@router.get("/reportes")
async def get_reportes(
    periodoLectivo: str | None = Query(default=None),
) -> dict[str, Any]:
    reportes = await dece_service.get_reportes(periodo_lectivo=periodoLectivo)
    return ok_response(data={"reportes": reportes})


@router.get("/reportes/resumen")
async def get_reportes_resumen(
    periodoLectivo: str | None = Query(default=None),
    nivel: str | None = Query(default=None),
    fechaInicio: str | None = Query(default=None),
    fechaFin: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await dece_service.get_resumen_reportes(
        periodo_lectivo=periodoLectivo,
        nivel=nivel,
        fecha_inicio=fechaInicio,
        fecha_fin=fechaFin,
    )
    return ok_response(data=data)


@router.get("/casos/{seguimientoId}/historial")
async def get_caso_historial(
    seguimientoId: str,
    fechaInicio: str | None = Query(default=None),
    fechaFin: str | None = Query(default=None),
    categoriaId: str | None = Query(default=None),
    page: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await dece_service.get_historial_alumno_caso(
        seguimiento_id_param=seguimientoId,
        fecha_inicio=fechaInicio,
        fecha_fin=fechaFin,
        categoria_id_param=categoriaId,
        page_param=page,
    )
    return ok_response(data=data)

