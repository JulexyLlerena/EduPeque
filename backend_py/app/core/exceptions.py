import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from psycopg import errors as pg_errors
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("edupeque.errors")

PG_BAD_REQUEST_SQLSTATES = {"22001", "23502", "22P02", "22007", "22008", "23514"}


class AppError(Exception):
    """Error controlado de aplicación con código HTTP y mensaje uniforme."""

    def __init__(self, status_code: int, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details


def _error_payload(message: str, details: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"ok": False, "message": message}
    if details is not None:
        payload["details"] = details
    return payload


def _map_pg_error(exc: Exception) -> tuple[int, str] | None:
    sqlstate = getattr(exc, "sqlstate", None)
    diag = getattr(exc, "diag", None)
    primary_msg = getattr(diag, "message_primary", None) if diag else None

    if sqlstate == "EP404":
        return 404, primary_msg or "Recurso no encontrado."
    if sqlstate == "EP409":
        return 409, primary_msg or "Conflicto con el estado actual del recurso."
    if isinstance(exc, pg_errors.UniqueViolation) or sqlstate == "23505":
        return 409, "Ya existe un registro con ese valor único."
    if isinstance(exc, pg_errors.ForeignKeyViolation) or sqlstate == "23503":
        return 400, "El recurso relacionado especificado no existe."
    if sqlstate in PG_BAD_REQUEST_SQLSTATES:
        return 400, "Uno o más campos exceden la longitud permitida o tienen formato inválido."
    return None


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        first_msg = "Los datos enviados no son válidos."
        if errors:
            raw_msg = str(errors[0].get("msg", "")).replace("Value error, ", "")
            if raw_msg:
                first_msg = raw_msg
        safe_details = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": str(err.get("msg", "")).replace("Value error, ", ""),
            }
            for err in errors
        ]
        return JSONResponse(
            status_code=400,
            content=_error_payload(first_msg, safe_details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse | PlainTextResponse:
        if exc.status_code == 404 and not request.url.path.startswith("/api/"):
            return PlainTextResponse("Recurso no encontrado.", status_code=404)
        message = (
            "Recurso de API no encontrado."
            if exc.status_code == 404
            else str(exc.detail or "Error al procesar la solicitud.")
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(message),
        )

    @app.exception_handler(pg_errors.Error)
    async def postgres_error_handler(_request: Request, exc: pg_errors.Error) -> JSONResponse:
        mapped = _map_pg_error(exc)
        if mapped:
            status_code, message = mapped
            return JSONResponse(status_code=status_code, content=_error_payload(message))
        logger.exception("[EduPeque PostgreSQL Error]")
        return JSONResponse(
            status_code=500,
            content=_error_payload("Ocurrió un error interno en el servidor."),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        logger.exception("[EduPeque Error]")
        return JSONResponse(
            status_code=500,
            content=_error_payload("Ocurrió un error interno en el servidor."),
        )
