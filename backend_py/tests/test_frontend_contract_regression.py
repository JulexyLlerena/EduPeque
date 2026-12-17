import time

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.main import create_app
from tests.conftest import make_test_client

FRONTEND_PAGES = [
    "/index.html",
    "/pages/docente/mi-aula.html",
    "/pages/docente/registrar-conducta.html",
    "/pages/docente/historial-alumnos.html",
    "/pages/docente/codigos-vinculacion.html",
    "/pages/docente/administracion.html",
    "/pages/familia/resumen.html",
    "/pages/familia/historial.html",
    "/pages/familia/vinculacion.html",
    "/pages/familia/mi-aventura.html",
    "/pages/familia/juego-memoria.html",
    "/pages/familia/juego-resultados.html",
    "/pages/familia/mi-avatar.html",
    "/pages/dece/seguimiento.html",
]


def test_frontend_static_pages_and_api_contract_shapes() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    admin_email = f"reg.admin.{suffix}@edupeque.local"
    pw = f"RegPass#{suffix}"
    uid = did = aula_id = alumno_id = None

    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            rol_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Reg', 'Admin', TRUE) RETURNING id
                """,
                (rol_id, admin_email, hash_password(pw, rounds=4)),
            )
            uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO docentes (usuario_id, es_administrador, especialidad, activo)
                VALUES (%s, TRUE, 'Inicial', TRUE) RETURNING id
                """,
                (uid,),
            )
            did = cur.fetchone()[0]
            conn.commit()

        with make_test_client(app) as client:
            # 1. Las 14 páginas del prototipo deben servirse con HTTP 200
            for page in FRONTEND_PAGES:
                res = client.get(page)
                assert res.status_code == 200, f"Falló carga de {page}"

            # 2. Contrato exacto de login.js y auth-guard.js
            login_res = client.post(
                "/api/auth/login",
                json={"correo": admin_email, "password": pw, "rol": "DOCENTE", "recordarme": False},
            )
            assert login_res.status_code == 200
            cookie = client.cookies.get(SESSION_COOKIE_NAME)
            assert cookie is not None
            hdr = {"Cookie": f"{SESSION_COOKIE_NAME}={cookie}"}
            client.cookies.clear()

            u = login_res.json()["data"]["user"]
            for key in ("id", "correo", "nombres", "apellidos", "rol", "docenteId", "esAdministrador"):
                assert key in u

            me_res = client.get("/api/auth/me", headers=hdr)
            assert me_res.status_code == 200
            assert "user" in me_res.json()["data"]

            # 3. Contrato de administracion.js
            aula_res = client.post(
                "/api/docente/admin/aulas",
                headers=hdr,
                json={
                    "nombre": str(600000 + (suffix % 90000)),
                    "nivel": "Educación Inicial",
                    "curso": "Inicial 2",
                    "paralelo": f"R{(suffix % 90) + 1}",
                    "periodoLectivo": "2026",
                    "capacidad": 10,
                },
            )
            assert aula_res.status_code == 201
            aula_obj = aula_res.json()["data"]["aula"]
            aula_id = aula_obj["id"]
            expected_aula_keys = {
                "id", "nombre", "nivel", "curso", "paralelo",
                "periodo_lectivo", "capacidad", "activa",
            }
            assert expected_aula_keys <= set(aula_obj)

            assert (
                client.post(
                    "/api/docente/admin/asignaciones",
                    headers=hdr,
                    json={"docenteId": did, "aulaId": aula_id, "esTitular": True},
                ).status_code
                == 201
            )

            al_res = client.post(
                "/api/docente/admin/alumnos",
                headers=hdr,
                json={
                    "nombres": "Camila",
                    "apellidos": f"Reg{suffix}",
                    "fechaNacimiento": "2022-07-20",
                    "avatarCodigo": "cielo",
                    "aulaId": aula_id,
                },
            )
            assert al_res.status_code == 201
            al_obj = al_res.json()["data"]["alumno"]
            alumno_id = al_obj["id"]
            assert isinstance(al_obj["fecha_nacimiento"], str)
            assert len(al_obj["fecha_nacimiento"]) == 10  # YYYY-MM-DD para .slice(0, 10) en JS

            # 4. Contratos de mi-aula.js, registrar-conducta.js, historial-alumnos.js y códigos
            panel_res = client.get(f"/api/docente/panel?aulaId={aula_id}&page=1", headers=hdr)
            assert panel_res.status_code == 200
            p_data = panel_res.json()["data"]
            assert {"aulas", "aulaActiva", "kpis", "alumnos"} <= set(p_data)
            assert {"alumnosEnAula", "registrosHoy", "enSeguimiento"} <= set(p_data["kpis"])
            assert {"total", "page", "pageSize", "totalPages", "items"} <= set(p_data["alumnos"])
            expected_al_keys = {
                "id",
                "nombres",
                "apellidos",
                "edad",
                "avatar_codigo",
                "total_registros",
                "requiere_seguimiento",
            }
            assert expected_al_keys <= set(p_data["alumnos"]["items"][0])

            cats_res = client.get("/api/docente/categorias", headers=hdr)
            assert cats_res.status_code == 200
            assert len(cats_res.json()["data"]["categorias"]) >= 3

            cond_res = client.post(
                "/api/docente/conducta",
                headers=hdr,
                json={
                    "alumnoId": alumno_id,
                    "categoriaId": 1,
                    "puntaje": 5,
                    "observacion": "Excelente colaboración en juego grupal.",
                    "requiereSeguimientoDece": False,
                },
            )
            assert cond_res.status_code == 201

            hist_res = client.get(f"/api/docente/alumnos/{alumno_id}/historial?page=1", headers=hdr)
            assert hist_res.status_code == 200
            h_data = hist_res.json()["data"]
            assert {"registrosTotales", "promedioPeriodo", "registrosConSeguimiento"} <= set(
                h_data["kpis"]
            )
            expected_hist_keys = {
                "id",
                "puntaje",
                "observacion",
                "requiere_seguimiento_dece",
                "fecha_registro",
                "categoria_nombre",
            }
            assert expected_hist_keys <= set(h_data["registros"]["items"][0])

            code_res = client.post(
                "/api/docente/codigos",
                headers=hdr,
                json={"alumnoId": alumno_id, "diasVigencia": 7},
            )
            assert code_res.status_code == 201
            assert {"id", "codigo", "alumnoNombre", "estado", "fechaExpiracion"} <= set(
                code_res.json()["data"]
            )

            list_codes = client.get("/api/docente/codigos", headers=hdr)
            assert list_codes.status_code == 200
            assert {"id", "codigo", "alumno_nombre", "aula_nombre", "estado", "fecha_expiracion"} <= set(
                list_codes.json()["data"]["codigos"][0]
            )
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            if alumno_id:
                cur.execute("DELETE FROM codigos_invitacion WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM registros_conducta WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM matriculas WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (alumno_id,))
            if aula_id:
                cur.execute("DELETE FROM asignaciones_docente WHERE aula_id = %s", (aula_id,))
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            if uid:
                cur.execute(
                    "DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',)
                )
            if did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (did,))
            if uid:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
