from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import require_docente_admin
from app.schemas.common import ok_response
from app.schemas.docente import (
    AlumnoCreateRequest,
    AlumnoEstadoRequest,
    AlumnoMatriculaRequest,
    AlumnoUpdateRequest,
    AsignacionCreateRequest,
    AsignacionEstadoRequest,
    AulaEstadoRequest,
    AulaPayloadRequest,
    DocenteCreateRequest,
    DocenteEstadoRequest,
    DocenteUpdateRequest,
    PersonalDeceCreateRequest,
    PersonalDeceEstadoRequest,
)
from app.services import admin_docente_service

router = APIRouter(
    prefix="/docente/admin",
    tags=["docente-admin"],
    dependencies=[Depends(require_docente_admin)],
)


@router.get("/docentes")
async def list_docentes() -> dict[str, Any]:
    docentes = await admin_docente_service.list_docentes()
    return ok_response(data={"docentes": docentes})


@router.post("/docentes", status_code=201)
async def create_docente(payload: DocenteCreateRequest) -> dict[str, Any]:
    docente = await admin_docente_service.create_docente(payload)
    return ok_response(data={"docente": docente}, message="Docente creado correctamente.")


@router.put("/docentes/{docenteId}")
async def update_docente(docenteId: str, payload: DocenteUpdateRequest) -> dict[str, Any]:
    docente = await admin_docente_service.update_docente(docenteId, payload)
    return ok_response(data={"docente": docente}, message="Docente actualizado.")


@router.patch("/docentes/{docenteId}/estado")
async def toggle_docente_status(
    docenteId: str,
    payload: DocenteEstadoRequest,
    current_user: dict[str, Any] = Depends(require_docente_admin),
) -> dict[str, Any]:
    docente = await admin_docente_service.toggle_docente_status(
        docenteId, payload.activo, current_user
    )
    return ok_response(data={"docente": docente}, message="Estado del docente actualizado.")


@router.get("/aulas")
async def list_aulas() -> dict[str, Any]:
    aulas = await admin_docente_service.list_aulas()
    return ok_response(data={"aulas": aulas})


@router.post("/aulas", status_code=201)
async def create_aula(payload: AulaPayloadRequest) -> dict[str, Any]:
    aula = await admin_docente_service.create_aula(payload)
    return ok_response(data={"aula": aula}, message="Aula registrada correctamente.")


@router.put("/aulas/{aulaId}")
async def update_aula(aulaId: str, payload: AulaPayloadRequest) -> dict[str, Any]:
    aula = await admin_docente_service.update_aula(aulaId, payload)
    return ok_response(data={"aula": aula}, message="Aula actualizada correctamente.")


@router.patch("/aulas/{aulaId}/estado")
async def toggle_aula_status(aulaId: str, payload: AulaEstadoRequest) -> dict[str, Any]:
    aula = await admin_docente_service.toggle_aula_status(aulaId, payload.activa)
    return ok_response(data={"aula": aula}, message="Estado del aula actualizado.")


@router.get("/asignaciones")
async def list_asignaciones() -> dict[str, Any]:
    asignaciones = await admin_docente_service.list_asignaciones()
    return ok_response(data={"asignaciones": asignaciones})


@router.post("/asignaciones", status_code=201)
async def assign_docente(payload: AsignacionCreateRequest) -> dict[str, Any]:
    asignacion = await admin_docente_service.assign_docente(payload)
    return ok_response(data={"asignacion": asignacion}, message="Docente asignado al aula.")


@router.patch("/asignaciones/{asignacionId}/estado")
async def toggle_asignacion_status(
    asignacionId: str, payload: AsignacionEstadoRequest
) -> dict[str, Any]:
    result = await admin_docente_service.toggle_asignacion_status(asignacionId, payload.activo)
    return ok_response(data=result, message="Estado de asignación actualizado.")


@router.get("/alumnos")
async def list_alumnos() -> dict[str, Any]:
    alumnos = await admin_docente_service.list_alumnos()
    return ok_response(data={"alumnos": alumnos})


@router.post("/alumnos", status_code=201)
async def create_alumno(payload: AlumnoCreateRequest) -> dict[str, Any]:
    alumno = await admin_docente_service.create_alumno(payload)
    return ok_response(data={"alumno": alumno}, message="Alumno registrado correctamente.")


@router.put("/alumnos/{alumnoId}")
async def update_alumno(alumnoId: str, payload: AlumnoUpdateRequest) -> dict[str, Any]:
    alumno = await admin_docente_service.update_alumno(alumnoId, payload)
    return ok_response(data={"alumno": alumno}, message="Alumno actualizado correctamente.")


@router.patch("/alumnos/{alumnoId}/estado")
async def toggle_alumno_status(alumnoId: str, payload: AlumnoEstadoRequest) -> dict[str, Any]:
    alumno = await admin_docente_service.toggle_alumno_status(alumnoId, payload.activo)
    return ok_response(data={"alumno": alumno}, message="Estado del alumno actualizado.")


@router.put("/alumnos/{alumnoId}/matricula")
async def matricular_alumno(alumnoId: str, payload: AlumnoMatriculaRequest) -> dict[str, Any]:
    alumno = await admin_docente_service.matricular_alumno(alumnoId, payload)
    return ok_response(data={"alumno": alumno}, message="Matrícula actualizada correctamente.")


@router.get("/dece")
async def list_personal_dece() -> dict[str, Any]:
    personal = await admin_docente_service.list_personal_dece()
    return ok_response(data={"personalDece": personal})


@router.post("/dece", status_code=201)
async def create_personal_dece(payload: PersonalDeceCreateRequest) -> dict[str, Any]:
    personal = await admin_docente_service.create_personal_dece(payload)
    return ok_response(
        data={"personalDece": personal},
        message="Personal DECE registrado correctamente.",
    )


@router.patch("/dece/{personalDeceId}/estado")
async def toggle_personal_dece_status(
    personalDeceId: str, payload: PersonalDeceEstadoRequest
) -> dict[str, Any]:
    personal = await admin_docente_service.toggle_personal_dece_status(
        personalDeceId, payload.activo
    )
    return ok_response(
        data={"personalDece": personal},
        message="Estado del personal DECE actualizado.",
    )

