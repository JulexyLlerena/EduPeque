import asyncio
import base64
import hashlib
import hmac
from datetime import date, timedelta
from urllib.parse import quote

import pytest
from pydantic import ValidationError

from app.core.exceptions import AppError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import _sign_sid, unsign_sid
from app.core.utils import (
    ALPHABET,
    generate_invitation_code,
    is_valid_birth_date,
    is_valid_email,
    is_valid_phone,
    parse_positive_int,
)
from app.main import create_app
from app.repositories import dece_repository
from app.schemas.dece import DeceEstadoUpdateRequest
from app.schemas.docente import (
    AlumnoCreateRequest,
    AulaEstadoRequest,
    AulaPayloadRequest,
    ConductaCreateRequest,
)
from app.schemas.familia_infantil import AvatarUpdateRequest, VincularCodigoRequest
from app.services import dece_service
from tests.conftest import make_test_client


def test_utils_validators_and_code_generator() -> None:
    for _ in range(25):
        code = generate_invitation_code()
        assert len(code) == 8
        assert all(ch in ALPHABET for ch in code)

    assert is_valid_email("docente@edupeque.edu") is True
    assert is_valid_email("invalido@") is False
    assert is_valid_phone("+593 99 123 4567") is True
    assert is_valid_phone("abc") is False
    assert is_valid_birth_date("2021-03-15") is True
    assert is_valid_birth_date("1800-01-01") is False
    assert is_valid_birth_date((date.today() + timedelta(days=1)).isoformat()) is False
    assert parse_positive_int("12") == 12
    assert parse_positive_int("0") is None
    assert parse_positive_int(True) is None


def test_pydantic_strict_validation_rules() -> None:
    with pytest.raises(ValidationError):
        AulaEstadoRequest(activa="false")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        ConductaCreateRequest(
            alumnoId=1,
            categoriaId=1,
            puntaje=6,
            observacion="Observación válida",
            requiereSeguimientoDece=False,
        )

    with pytest.raises(ValidationError):
        AulaPayloadRequest(nombre="A" * 81, nivel="Inicial 2", periodoLectivo="2026")

    with pytest.raises(ValidationError):
        AlumnoCreateRequest(
            nombres="Ana",
            apellidos="Lopez",
            fechaNacimiento="2099-01-01",
        )

    with pytest.raises(ValidationError):
        AvatarUpdateRequest(avatarCodigo="no_existe")

    linked = VincularCodigoRequest(codigo=" edu8k2p4 ", parentesco="Madre")
    assert linked.codigo == "EDU8K2P4"


def test_express_cookie_signature_compatibility() -> None:
    secret = "secreto_compartido_edupeque_2026"
    sid = "StGTW6MO6gJyG7Mm6Shj9o3MXSjWIurr"

    # Formato exacto de express-session + cookie-signature (URL-encoded s:<sid>.<hmac_b64_sin_=>)
    digest = hmac.new(secret.encode("utf-8"), sid.encode("utf-8"), hashlib.sha256).digest()
    mac = base64.b64encode(digest).decode("ascii").rstrip("=")
    express_cookie = quote(f"s:{sid}.{mac}", safe="")

    assert unsign_sid(express_cookie, secret) == sid
    assert unsign_sid(f'"s:{sid}.{mac}"', secret) == sid
    assert _sign_sid(sid, secret) == f"s:{sid}.{mac}"

    # Soporte para sid con punto intermedio usando rpartition
    sid_with_dot = "abc.def123"
    assert unsign_sid(_sign_sid(sid_with_dot, secret), secret) == sid_with_dot

    # Cookie alterada o secreto incorrecto debe rechazarse
    assert unsign_sid(f"s:{sid}.tampered", secret) is None
    assert unsign_sid(express_cookie, "otro_secreto") is None


def test_rate_limiter_and_payload_size_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60, error_message="Limitado")
    limiter.check("127.0.0.1")
    limiter.check("127.0.0.1")
    with pytest.raises(AppError) as exc_info:
        limiter.check("127.0.0.1")
    assert exc_info.value.status_code == 429

    app = create_app()
    with make_test_client(app) as client:
        oversized = {"correo": "a@b.ec", "password": "x" * 270_000}
        res = client.post("/api/auth/login", json=oversized)
        assert res.status_code == 413
        assert res.json()["ok"] is False


def test_dece_state_transition_rules_unit(monkeypatch: pytest.MonkeyPatch) -> None:
    current_state = {"estado": "CERRADO"}

    async def fake_find_caso(_sid: int) -> dict[str, object]:
        return {"id": 10, "estado": current_state["estado"]}

    async def fake_update_estado(_sid: int, nuevo: str) -> bool:
        current_state["estado"] = nuevo
        return True

    monkeypatch.setattr(dece_repository, "find_caso_by_id", fake_find_caso)
    monkeypatch.setattr(dece_repository, "update_estado_caso", fake_update_estado)

    with pytest.raises(AppError) as exc_info:
        asyncio.run(
            dece_service.cambiar_estado_caso(
                "10", DeceEstadoUpdateRequest(estado="PENDIENTE_REVISION")
            )
        )
    assert exc_info.value.status_code == 409

    reopened = asyncio.run(
        dece_service.cambiar_estado_caso(
            "10", DeceEstadoUpdateRequest(estado="EN_ACOMPANAMIENTO")
        )
    )
    assert reopened["estado"] == "EN_ACOMPANAMIENTO"
