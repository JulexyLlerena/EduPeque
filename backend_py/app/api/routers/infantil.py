from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import require_role
from app.schemas.common import ok_response
from app.schemas.familia_infantil import AvatarUpdateRequest, ResultadoJuegoRequest
from app.services import familia_infantil_service

router = APIRouter(
    prefix="/infantil",
    tags=["infantil"],
    dependencies=[Depends(require_role("REPRESENTANTE"))],
)


@router.get("/alumnos/{alumnoId}/aventura")
async def get_aventura(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.get_aventura(user, alumnoId)
    return ok_response(data=data)


@router.patch("/alumnos/{alumnoId}/avatar")
async def actualizar_avatar(
    alumnoId: str,
    payload: AvatarUpdateRequest,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.actualizar_avatar(user, alumnoId, payload)
    return ok_response(data=data, message="¡Tu avatar ha sido guardado!")


@router.post("/alumnos/{alumnoId}/misiones/{actividadId}/iniciar")
async def iniciar_mision(
    alumnoId: str,
    actividadId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.iniciar_mision(user, alumnoId, actividadId)
    return ok_response(data=data, message="¡Misión iniciada!")


@router.post("/alumnos/{alumnoId}/misiones/{actividadId}/completar")
async def completar_mision(
    alumnoId: str,
    actividadId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.completar_mision(user, alumnoId, actividadId)
    return ok_response(data=data, message="¡Misión completada!")


@router.get("/alumnos/{alumnoId}/juegos/resultados")
async def listar_resultados_juegos(
    alumnoId: str,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    resultados = await familia_infantil_service.listar_resultados_juegos(user, alumnoId)
    return ok_response(data={"resultados": resultados})


@router.post("/alumnos/{alumnoId}/juegos/resultados", status_code=201)
async def guardar_resultado_juego(
    alumnoId: str,
    payload: ResultadoJuegoRequest,
    user: dict[str, Any] = Depends(require_role("REPRESENTANTE")),
) -> dict[str, Any]:
    data = await familia_infantil_service.guardar_resultado_juego(user, alumnoId, payload)
    return ok_response(data=data, message="¡Lo lograste! Resultado guardado.")
