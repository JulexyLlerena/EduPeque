from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_role
from app.core.rate_limit import enforce_code_validation_rate_limit
from app.schemas.common import ok_response
from app.schemas.familia_infantil import VincularCodigoRequest
from app.services import familia_infantil_service

router = APIRouter(
    prefix="/familia",
    tags=["familia"],
    dependencies=[Depends(require_role("REPRESENTANTE"))],
)


@router.get(
    "/codigos/validar/{codigo}",
    dependencies=[Depends(enforce_code_validation_rate_limit)],
)
async def validar_codigo(codigo: str) -> dict[str, Any]:
    data = await familia_infantil_service.validar_codigo_familiar(codigo)
    return ok_response(data=data)


@router.post("/vincular", status_code=201)
async def vincular_hijo(
    payload: VincularCodigoRequest,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.vincular_hijo(user, payload)
    return ok_response(data=data, message="Vinculación familiar confirmada correctamente.")


@router.get("/hijos")
async def listar_hijos(
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    hijos = await familia_infantil_service.listar_hijos(user)
    return ok_response(data={"hijos": hijos})


@router.get("/hijos/{alumnoId}/resumen")
async def get_resumen_hijo(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.get_resumen_hijo(user, alumnoId)
    return ok_response(data=data)


@router.get("/hijos/{alumnoId}/historial")
async def get_historial_hijo(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
    fechaInicio: str | None = Query(default=None),
    fechaFin: str | None = Query(default=None),
    categoriaId: str | None = Query(default=None),
    page: str | None = Query(default=None),
) -> dict[str, Any]:
    data = await familia_infantil_service.get_historial_hijo(
        user=user,
        alumno_id_param=alumnoId,
        fecha_inicio=fechaInicio,
        fecha_fin=fechaFin,
        categoria_id_param=categoriaId,
        page_param=page,
    )
    return ok_response(data=data)
