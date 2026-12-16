import time

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password, unsign_sid
from app.main import create_app
from tests.conftest import make_test_client


def _create_temp_user_with_role(
    correo: str,
    password: str,
    rol_codigo: str,
    es_admin: bool = False,
    usuario_activo: bool = True,
    perfil_activo: bool = True,
) -> dict[str, int]:
    settings = get_settings()
    with psycopg.connect(build_conninfo(settings)) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = %s", (rol_codigo,))
            rol_id = cur.fetchone()[0]
            pw_hash = hash_password(password, rounds=4)
            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Usuario', 'Prueba', %s)
                RETURNING id
                """,
                (rol_id, correo, pw_hash, usuario_activo),
            )
            usuario_id = cur.fetchone()[0]
            perfil_id = 0
            if rol_codigo == "DOCENTE":
                cur.execute(
                    """
                    INSERT INTO docentes (usuario_id, es_administrador, especialidad, activo)
                    VALUES (%s, %s, 'Inicial', %s)
                    RETURNING id
                    """,
                    (usuario_id, es_admin, perfil_activo),
                )
                perfil_id = cur.fetchone()[0]
            elif rol_codigo == "DECE":
                cur.execute(
                    """
                    INSERT INTO personal_dece (usuario_id, cargo, activo)
                    VALUES (%s, 'Orientación', %s)
                    RETURNING id
                    """,
                    (usuario_id, perfil_activo),
                )
                perfil_id = cur.fetchone()[0]
            elif rol_codigo == "REPRESENTANTE":
                cur.execute(
                    """
                    INSERT INTO representantes (usuario_id, telefono_contacto, activo)
                    VALUES (%s, '0999999999', %s)
                    RETURNING id
                    """,
                    (usuario_id, perfil_activo),
                )
                perfil_id = cur.fetchone()[0]
        conn.commit()
    return {"usuario_id": usuario_id, "perfil_id": perfil_id}


def _cleanup_temp_user(usuario_id: int, rol_codigo: str) -> None:
    settings = get_settings()
    with psycopg.connect(build_conninfo(settings)) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {usuario_id}%',))
            if rol_codigo == "DOCENTE":
                cur.execute("DELETE FROM docentes WHERE usuario_id = %s", (usuario_id,))
            elif rol_codigo == "DECE":
                cur.execute("DELETE FROM personal_dece WHERE usuario_id = %s", (usuario_id,))
            elif rol_codigo == "REPRESENTANTE":
                cur.execute("DELETE FROM representantes WHERE usuario_id = %s", (usuario_id,))
            cur.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
        conn.commit()


def test_login_session_me_logout_and_tampered_cookie() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)
    correo = f"auth.doc.{suffix}@edupeque.local"
    password = f"AuthPass#{suffix}"
    ids = _create_temp_user_with_role(correo, password, "DOCENTE", es_admin=False)

    try:
        with make_test_client(app) as client:
            # 1. Sin cookie -> 401
            assert client.get("/api/auth/me").status_code == 401

            # 2. Cookie manipulada -> 401
            client.cookies.set(SESSION_COOKIE_NAME, "s:fake-sid.invalidsig")
            assert client.get("/api/auth/me").status_code == 401
            client.cookies.clear()

            # 3. Contraseña incorrecta o correo inexistente -> 401 uniforme
            bad1 = client.post(
                "/api/auth/login",
                json={"correo": correo, "password": "WrongPassword", "rol": "DOCENTE"},
            )
            bad2 = client.post(
                "/api/auth/login",
                json={
                    "correo": f"noexiste.{suffix}@edupeque.local",
                    "password": "WrongPassword",
                    "rol": "DOCENTE",
                },
            )
            assert bad1.status_code == 401
            assert bad2.status_code == 401
            assert bad1.json()["message"] == bad2.json()["message"]

            # 4. Login válido con firma HMAC y sesión en PG
            login_res = client.post(
                "/api/auth/login",
                json={"correo": correo, "password": password, "rol": "DOCENTE", "recordarme": True},
            )
            assert login_res.status_code == 200
            body = login_res.json()
            assert body["ok"] is True
            assert body["data"]["user"]["correo"] == correo
            assert body["data"]["user"]["rol"] == "DOCENTE"

            cookie_val = client.cookies.get(SESSION_COOKIE_NAME)
            sid = unsign_sid(cookie_val, settings.session_secret.get_secret_value())
            assert sid is not None

            # 5. /api/auth/me devuelve el usuario autenticado
            me_res = client.get("/api/auth/me")
            assert me_res.status_code == 200
            assert me_res.json()["data"]["user"]["id"] == ids["usuario_id"]

            # 6. Verificar cabeceras de seguridad
            assert me_res.headers.get("x-content-type-options") == "nosniff"
            assert me_res.headers.get("x-frame-options") == "DENY"

            # 7. Logout revoca sesión en BD
            logout_res = client.post("/api/auth/logout")
            assert logout_res.status_code == 200
            assert client.get("/api/auth/me").status_code == 401
    finally:
        _cleanup_temp_user(ids["usuario_id"], "DOCENTE")


def test_no_role_enumeration_on_wrong_password_and_inactive_profile_blocked() -> None:
    app = create_app()
    suffix = int(time.time() * 1000)
    correo_dece = f"auth.dece.{suffix}@edupeque.local"
    password = f"DecePass#{suffix}"
    ids = _create_temp_user_with_role(correo_dece, password, "DECE", perfil_activo=False)

    try:
        with make_test_client(app) as client:
            # Aunque rol o estado difieran, si la clave falla debe devolver 401
            wrong_pw = client.post(
                "/api/auth/login",
                json={"correo": correo_dece, "password": "Incorrecta", "rol": "DOCENTE"},
            )
            assert wrong_pw.status_code == 401

            # Con clave correcta pero perfil DECE desactivado -> 403
            inactive_res = client.post(
                "/api/auth/login",
                json={"correo": correo_dece, "password": password, "rol": "DECE"},
            )
            assert inactive_res.status_code == 403
    finally:
        _cleanup_temp_user(ids["usuario_id"], "DECE")


def test_csrf_blocks_untrusted_origin_and_rate_limit_blocks_brute_force() -> None:
    app = create_app()
    with make_test_client(app) as client:
        csrf_res = client.post(
            "/api/auth/login",
            headers={"Origin": "https://atacante.evil"},
            json={"correo": "nadie@edupeque.local", "password": "Password123", "rol": "DOCENTE"},
        )
        assert csrf_res.status_code == 403
        assert "CSRF" in csrf_res.json()["message"]

        for _ in range(30):
            r = client.post(
                "/api/auth/login",
                headers={"Origin": "http://localhost:3000"},
                json={"correo": "nadie@edupeque.local", "password": "Password123", "rol": "DOCENTE"},
            )
            assert r.status_code == 401

        blocked = client.post(
            "/api/auth/login",
            headers={"Origin": "http://localhost:3000"},
            json={"correo": "nadie@edupeque.local", "password": "Password123", "rol": "DOCENTE"},
        )
        assert blocked.status_code == 429
