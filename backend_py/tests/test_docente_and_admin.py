import time

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.main import create_app
from tests.conftest import make_test_client


def _seed_docente_user(correo: str, password: str, es_admin: bool) -> tuple[int, int]:
    settings = get_settings()
    with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
        rol_id = cur.fetchone()[0]
        cur.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
            VALUES (%s, %s, %s, 'Docente', 'Test', TRUE)
            RETURNING id
            """,
            (rol_id, correo, hash_password(password, rounds=4)),
        )
        uid = cur.fetchone()[0]
        cur.execute(
            """
            INSERT INTO docentes (usuario_id, es_administrador, especialidad, activo)
            VALUES (%s, %s, 'Inicial', TRUE)
            RETURNING id
            """,
            (uid, es_admin),
        )
        did = cur.fetchone()[0]
        conn.commit()
    return uid, did


def _login_cookie(client, correo: str, password: str) -> dict[str, str]:
    client.cookies.clear()
    res = client.post(
        "/api/auth/login",
        json={"correo": correo, "password": password, "rol": "DOCENTE"},
    )
    assert res.status_code == 200
    val = client.cookies.get(SESSION_COOKIE_NAME)
    assert val is not None
    client.cookies.clear()
    return {"Cookie": f"{SESSION_COOKIE_NAME}={val}"}


def test_full_docente_and_admin_lifecycle_with_isolation() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    admin_email = f"admin.py.{suffix}@edupeque.local"
    doc_email = f"doc.py.{suffix}@edupeque.local"
    pw = f"DocPass#{suffix}"

    admin_uid, admin_did = _seed_docente_user(admin_email, pw, es_admin=True)
    doc_uid, doc_did = _seed_docente_user(doc_email, pw, es_admin=False)

    created_doc_id = None
    created_doc_uid = None
    aula1_id = None
    aula2_id = None
    alumno1_id = None
    alumno2_id = None

    try:
        with make_test_client(app) as client:
            admin_hdr = _login_cookie(client, admin_email, pw)
            doc_hdr = _login_cookie(client, doc_email, pw)

            # Docente normal no puede acceder a rutas administrativas
            assert client.get("/api/docente/admin/aulas", headers=doc_hdr).status_code == 403

            # Admin crea docente, aula1 (capacidad 1), aula2, asigna doc a aula1 únicamente
            new_doc_res = client.post(
                "/api/docente/admin/docentes",
                headers=admin_hdr,
                json={
                    "nombres": "Elena",
                    "apellidos": f"Gomez{suffix}",
                    "correo": f"elena.{suffix}@edupeque.local",
                    "password": pw,
                    "especialidad": "Parvularia",
                    "esAdministrador": False,
                },
            )
            assert new_doc_res.status_code == 201
            created_doc = new_doc_res.json()["data"]["docente"]
            created_doc_id = created_doc["id"]
            created_doc_uid = created_doc["usuario_id"]

            a1_res = client.post(
                "/api/docente/admin/aulas",
                headers=admin_hdr,
                json={
                    "nombre": str(700000 + (suffix % 90000)),
                    "nivel": "Educación Inicial",
                    "curso": "Inicial 1",
                    "paralelo": f"P{(suffix % 90) + 1}",
                    "periodoLectivo": "2026",
                    "capacidad": 1,
                },
            )
            assert a1_res.status_code == 201
            aula1_id = a1_res.json()["data"]["aula"]["id"]

            a2_res = client.post(
                "/api/docente/admin/aulas",
                headers=admin_hdr,
                json={
                    "nombre": str(800000 + (suffix % 90000)),
                    "nivel": "Educación Inicial",
                    "curso": "Inicial 2",
                    "paralelo": f"Q{(suffix % 90) + 1}",
                    "periodoLectivo": "2026",
                    "capacidad": 5,
                },
            )
            assert a2_res.status_code == 201
            aula2_id = a2_res.json()["data"]["aula"]["id"]

            assert (
                client.post(
                    "/api/docente/admin/asignaciones",
                    headers=admin_hdr,
                    json={"docenteId": doc_did, "aulaId": aula1_id, "esTitular": True},
                ).status_code
                == 201
            )

            # Admin crea alumno1 en aula1 y alumno2 en aula2
            al1_res = client.post(
                "/api/docente/admin/alumnos",
                headers=admin_hdr,
                json={
                    "nombres": "Mateo",
                    "apellidos": f"Py{suffix}",
                    "fechaNacimiento": "2022-03-15",
                    "avatarCodigo": "menta",
                    "aulaId": aula1_id,
                },
            )
            assert al1_res.status_code == 201
            alumno1_id = al1_res.json()["data"]["alumno"]["id"]

            # Capacidad llena en aula1 -> segundo alumno falla con 409 desde SP
            cap_fail = client.post(
                "/api/docente/admin/alumnos",
                headers=admin_hdr,
                json={
                    "nombres": "Sofia",
                    "apellidos": f"Py{suffix}",
                    "fechaNacimiento": "2022-06-10",
                    "avatarCodigo": "sol",
                    "aulaId": aula1_id,
                },
            )
            assert cap_fail.status_code == 409

            al2_res = client.post(
                "/api/docente/admin/alumnos",
                headers=admin_hdr,
                json={
                    "nombres": "Sofia",
                    "apellidos": f"Py{suffix}",
                    "fechaNacimiento": "2022-06-10",
                    "avatarCodigo": "sol",
                    "aulaId": aula2_id,
                },
            )
            assert al2_res.status_code == 201
            alumno2_id = al2_res.json()["data"]["alumno"]["id"]

            # Docente normal ve panel de aula1, NO ve aula2 ni alumno2 (IDOR bloqueado -> 403)
            panel_res = client.get(f"/api/docente/panel?aulaId={aula1_id}", headers=doc_hdr)
            assert panel_res.status_code == 200
            panel_data = panel_res.json()["data"]
            assert panel_data["kpis"]["alumnosEnAula"] == 1
            assert panel_data["alumnos"]["items"][0]["id"] == alumno1_id
            assert isinstance(panel_data["alumnos"]["items"][0]["edad"], int)

            assert (
                client.get(f"/api/docente/panel?aulaId={aula2_id}", headers=doc_hdr).status_code
                == 403
            )
            assert (
                client.get(
                    f"/api/docente/alumnos/{alumno2_id}/historial", headers=doc_hdr
                ).status_code
                == 403
            )

            # Docente registra conducta con derivación DECE vía SP
            cond_res = client.post(
                "/api/docente/conducta",
                headers=doc_hdr,
                json={
                    "alumnoId": alumno1_id,
                    "categoriaId": 1,
                    "puntaje": 3,
                    "observacion": "Mostró dificultad al compartir bloques hoy.",
                    "requiereSeguimientoDece": True,
                },
            )
            assert cond_res.status_code == 201

            # Verificar KPIs actualizados e historial
            panel_after = client.get(
                f"/api/docente/panel?aulaId={aula1_id}&filtro=seguimiento", headers=doc_hdr
            )
            assert panel_after.status_code == 200
            assert panel_after.json()["data"]["kpis"]["registrosHoy"] == 1
            assert panel_after.json()["data"]["kpis"]["enSeguimiento"] == 1

            hist_res = client.get(
                f"/api/docente/alumnos/{alumno1_id}/historial", headers=doc_hdr
            )
            assert hist_res.status_code == 200
            assert hist_res.json()["data"]["kpis"]["registrosTotales"] == 1
            assert hist_res.json()["data"]["kpis"]["registrosConSeguimiento"] == 1

            # Generar, validar y revocar código; validar código ajeno -> 403
            code1_res = client.post(
                "/api/docente/codigos",
                headers=doc_hdr,
                json={"alumnoId": alumno1_id, "diasVigencia": 5},
            )
            assert code1_res.status_code == 201
            code1 = code1_res.json()["data"]["codigo"]
            code1_id = code1_res.json()["data"]["id"]

            val_ok = client.get(f"/api/docente/codigos/validar/{code1}", headers=doc_hdr)
            assert val_ok.status_code == 200
            assert val_ok.json()["data"]["valido"] is True

            code2_admin = client.post(
                "/api/docente/codigos",
                headers=admin_hdr,
                json={"alumnoId": alumno2_id, "diasVigencia": 5},
            ).json()["data"]["codigo"]
            assert (
                client.get(
                    f"/api/docente/codigos/validar/{code2_admin}", headers=doc_hdr
                ).status_code
                == 403
            )

            rev_res = client.patch(
                f"/api/docente/codigos/{code1_id}/revocar", headers=doc_hdr
            )
            assert rev_res.status_code == 200
            assert rev_res.json()["data"]["estado"] == "REVOCADO"
            assert (
                client.get(f"/api/docente/codigos/validar/{code1}", headers=doc_hdr).status_code
                == 409
            )
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            for al_id in [a for a in (alumno1_id, alumno2_id) if a]:
                cur.execute("DELETE FROM codigos_invitacion WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM seguimientos_dece WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM registros_conducta WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM matriculas WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (al_id,))
            for au_id in [a for a in (aula1_id, aula2_id) if a]:
                cur.execute("DELETE FROM asignaciones_docente WHERE aula_id = %s", (au_id,))
                cur.execute("DELETE FROM aulas WHERE id = %s", (au_id,))
            for uid in [u for u in (admin_uid, doc_uid, created_doc_uid) if u]:
                cur.execute(
                    "DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',)
                )
            if created_doc_id:
                cur.execute("DELETE FROM docentes WHERE id = %s", (created_doc_id,))
            if created_doc_uid:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (created_doc_uid,))
            cur.execute("DELETE FROM docentes WHERE id IN (%s, %s)", (admin_did, doc_did))
            cur.execute("DELETE FROM usuarios WHERE id IN (%s, %s)", (admin_uid, doc_uid))
            conn.commit()
