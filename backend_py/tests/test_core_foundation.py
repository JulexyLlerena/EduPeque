import asyncio
import sys

from fastapi.testclient import TestClient

from app.core.config import ENV_FILE_PATH, Settings
from app.core.exceptions import AppError
from app.main import create_app


def _make_client(app) -> TestClient:
    if sys.platform == "win32":
        return TestClient(
            app,
            backend="asyncio",
            backend_options={"loop_factory": asyncio.SelectorEventLoop},
        )
    return TestClient(app)


def test_settings_loads_root_env() -> None:
    assert ENV_FILE_PATH.exists()
    settings = Settings()
    settings.validate_startup()
    assert settings.db_name == "edupeque"
    assert settings.db_port == 5432


def test_health_and_frontend_static() -> None:
    app = create_app()

    @app.get("/api/_test_app_error")
    async def _err() -> None:
        raise AppError(409, "Conflicto de prueba")

    test_route = app.router.routes.pop()
    app.router.routes.insert(0, test_route)

    with _make_client(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json() == {"ok": True, "service": "edupeque-api", "database": "connected"}

        html_res = client.get("/index.html")
        assert html_res.status_code == 200
        assert "EduPeque" in html_res.text

        err_res = client.get("/api/_test_app_error")
        assert err_res.status_code == 409
        assert err_res.json() == {"ok": False, "message": "Conflicto de prueba"}

        nf_res = client.get("/api/inexistente")
        assert nf_res.status_code == 404
        assert nf_res.json() == {"ok": False, "message": "Recurso de API no encontrado."}
