from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_session_id_from_request, require_role
from app.core.config import Settings, get_settings
from app.core.rate_limit import enforce_code_validation_rate_limit, enforce_login_rate_limit
from app.core.security import set_session_cookie
from app.schemas.common import ok_response
from app.schemas.familia_infantil import RegistroFamiliarRequest, VincularCodigoRequest
from app.services import auth_service, familia_infantil_service

router = APIRouter(prefix="/familia", tags=["familia"])


# --- Onboarding público de primer representante mediante código de invitación ---


@router.get(
    "/registro/validar/{codigo}",
    dependencies=[Depends(enforce_code_validation_rate_limit)],
)
async def validar_codigo_publico(codigo: str) -> dict[str, Any]:
    data = await familia_infantil_service.validar_codigo_familiar(codigo)
    return ok_response(data=data)


@router.post(
    "/registro",
    status_code=201,
    dependencies=[Depends(enforce_login_rate_limit)],
)
async def registrar_familiar(
    payload: RegistroFamiliarRequest,
    response: Response,
    old_sid: str | None = Depends(get_session_id_from_request),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if old_sid:
        await auth_service.logout_session(old_sid)

    data, new_sid = await familia_infantil_service.registrar_familiar_y_vincular(payload, settings)
    set_session_cookie(response, new_sid, settings, remember_me=False)
    return ok_response(data=data, message="Cuenta familiar creada y vinculada correctamente.")


# --- Endpoints autenticados para representantes ---


@router.get(
    "/codigos/validar/{codigo}",
    dependencies=[Depends(require_role("REPRESENTANTE")), Depends(enforce_code_validation_rate_limit)],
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


@router.get("/categorias", dependencies=[Depends(require_role("REPRESENTANTE"))])
async def get_categorias() -> dict[str, Any]:
    categorias = await familia_infantil_service.get_categorias()
    return ok_response(data={"categorias": categorias})


@router.get("/hijos")
async def listar_hijos(
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    hijos = await familia_infantil_service.listar_hijos(user)
    return ok_response(data={"hijos": hijos})


@router.get("/hijos/{alumnoId}/resumen")
async def get_resumen_hijo(
    alumnoId: str,
    mes: str | None = Query(default=None),
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.get_resumen_hijo(user, alumnoId, mes_param=mes)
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


@router.get("/hijos/{alumnoId}/reporte", response_model=None)
async def descargar_reporte_hijo(
    alumnoId: str,
    formato: str = Query(default="json"),
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> Response | dict[str, Any]:
    result = await familia_infantil_service.generar_reporte_hijo(user, alumnoId, formato=formato)
    if isinstance(result, str):
        return Response(
            content=result,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="reporte_alumno_{alumnoId}.csv"'
            },
        )
    return ok_response(data=result)
