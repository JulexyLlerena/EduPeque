import time

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.main import create_app
from tests.conftest import make_test_client


def _login_hdr(client, correo: str, password: str, rol: str) -> dict[str, str]:
    client.cookies.clear()
    res = client.post(
        "/api/auth/login",
        json={"correo": correo, "password": password, "rol": rol},
    )
    assert res.status_code == 200
    val = client.cookies.get(SESSION_COOKIE_NAME)
    assert val is not None
    client.cookies.clear()
    return {"Cookie": f"{SESSION_COOKIE_NAME}={val}"}


def test_dece_workflow_transitions_trigger_and_cursor_reports() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    dece_email = f"dece.flow.{suffix}@edupeque.local"
    doc_email = f"doc.flow.{suffix}@edupeque.local"
    pw = f"DeceFlow#{suffix}"

    dece_uid = doc_uid = doc_did = aula_id = alumno_id = seguimiento_id = None
    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
            dece_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Lucia', 'DECE', TRUE)
                RETURNING id
                """,
                (dece_rol, dece_email, hash_password(pw, rounds=4)),
            )
            dece_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO personal_dece (usuario_id, cargo, activo)
                VALUES (%s, 'Psicóloga Infantil', TRUE)
                """,
                (dece_uid,),
            )

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Ana', 'Docente', TRUE)
                RETURNING id
                """,
                (doc_rol, doc_email, hash_password(pw, rounds=4)),
            )
            doc_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO docentes (usuario_id, es_administrador, activo)
                VALUES (%s, TRUE, TRUE) RETURNING id
                """,
                (doc_uid,),
            )
            doc_did = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 2', '2026', 10, TRUE)
                RETURNING id
                """,
                (f"Aula DECE {suffix}",),
            )
            aula_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Lucas', %s, '2022-02-02', 'cielo', TRUE)
                RETURNING id
                """,
                (f"Vega{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))
            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 3::SMALLINT, 2::SMALLINT,
                    'Presentó llanto al iniciar la jornada.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno_id, aula_id, doc_did),
            )
            seguimiento_id = cur.fetchone()[1]
            conn.commit()

        with make_test_client(app) as client:
            dece_hdr = _login_hdr(client, dece_email, pw, "DECE")
            doc_hdr = _login_hdr(client, doc_email, pw, "DOCENTE")

            # Docente no puede consultar rutas DECE
            assert client.get("/api/dece/panel", headers=doc_hdr).status_code == 403

            # Panel DECE
            panel_res = client.get(f"/api/dece/panel?aulaId={aula_id}", headers=dece_hdr)
            assert panel_res.status_code == 200
            casos = panel_res.json()["data"]["casos"]
            assert len(casos) == 1
            assert casos[0]["estado"] == "PENDIENTE_REVISION"

            # Al registrar observación interna sobre PENDIENTE_REVISION, trigger pasa a EN_ACOMPANAMIENTO
            obs_res = client.post(
                f"/api/dece/casos/{seguimiento_id}/observaciones",
                headers=dece_hdr,
                json={
                    "notaInterna": "Entrevista inicial confidencial realizada en aula.",
                    "proximoPaso": "Seguimiento semanal con docente titular.",
                },
            )
            assert obs_res.status_code == 201
            assert obs_res.json()["data"]["estado"] == "EN_ACOMPANAMIENTO"

            # Cerrar caso y verificar regla: CERRADO no permite volver directo a PENDIENTE_REVISION
            close_res = client.patch(
                f"/api/dece/casos/{seguimiento_id}/estado",
                headers=dece_hdr,
                json={"estado": "CERRADO"},
            )
            assert close_res.status_code == 200

            bad_reopen = client.patch(
                f"/api/dece/casos/{seguimiento_id}/estado",
                headers=dece_hdr,
                json={"estado": "PENDIENTE_REVISION"},
            )
            assert bad_reopen.status_code == 409

            obs_closed = client.post(
                f"/api/dece/casos/{seguimiento_id}/observaciones",
                headers=dece_hdr,
                json={"notaInterna": "Intento en caso cerrado."},
            )
            assert obs_closed.status_code == 409

            # Reporte consolidado con cursor fn_consolidado_dece_por_aula
            rep_res = client.get(
                "/api/dece/reportes?periodoLectivo=2026", headers=dece_hdr
            )
            assert rep_res.status_code == 200
            reportes = rep_res.json()["data"]["reportes"]
            target = next((r for r in reportes if r["aula_id"] == aula_id), None)
            assert target is not None
            assert target["total_casos"] == 1
            assert target["cerrados"] == 1
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            if seguimiento_id:
                cur.execute(
                    "DELETE FROM observaciones_dece WHERE seguimiento_id = %s",
                    (seguimiento_id,),
                )
                cur.execute("DELETE FROM seguimientos_dece WHERE id = %s", (seguimiento_id,))
            if alumno_id:
                cur.execute("DELETE FROM registros_conducta WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM matriculas WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (alumno_id,))
            if aula_id:
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            for uid in [u for u in (dece_uid, doc_uid) if u]:
                cur.execute(
                    "DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',)
                )
            if dece_uid:
                cur.execute("DELETE FROM personal_dece WHERE usuario_id = %s", (dece_uid,))
                cur.execute("DELETE FROM usuarios WHERE id = %s", (dece_uid,))
            if doc_did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (doc_did,))
            if doc_uid:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (doc_uid,))
            conn.commit()
