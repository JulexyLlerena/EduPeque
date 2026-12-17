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


def test_dece_observaciones_and_reportes_resumen_endpoints() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    dece_email = f"dece.obsrep.{suffix}@edupeque.local"
    doc_email = f"doc.obsrep.{suffix}@edupeque.local"
    pw = f"DeceObs#{suffix}"

    dece_uid = dece_pid = doc_uid = doc_did = aula_id = None
    alumno_id = seguimiento_id = alumno2_id = seguimiento2_id = None
    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
            dece_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Elena', 'Orientadora', TRUE)
                RETURNING id
                """,
                (dece_rol, dece_email, hash_password(pw, rounds=4)),
            )
            dece_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO personal_dece (usuario_id, cargo, activo)
                VALUES (%s, 'Psicopedagoga DECE', TRUE)
                RETURNING id
                """,
                (dece_uid,),
            )
            dece_pid = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Marco', 'Docente', TRUE)
                RETURNING id
                """,
                (doc_rol, doc_email, hash_password(pw, rounds=4)),
            )
            doc_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO docentes (usuario_id, es_administrador, activo)
                VALUES (%s, FALSE, TRUE) RETURNING id
                """,
                (doc_uid,),
            )
            doc_did = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 2', '2098', 15, TRUE)
                RETURNING id
                """,
                (f"AulaObsRep {suffix}",),
            )
            aula_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Mateo', %s, '2022-04-12', 'menta', TRUE)
                RETURNING id
                """,
                (f"Solis{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))
            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 1::SMALLINT, 2::SMALLINT,
                    'Requiere acompañamiento emocional en aula.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno_id, aula_id, doc_did),
            )
            seguimiento_id = cur.fetchone()[1]

            cur.execute(
                """
                INSERT INTO observaciones_dece
                  (seguimiento_id, personal_dece_id, nota_interna, proximo_paso)
                VALUES
                  (%s, %s, 'Primera entrevista diagnóstica del alumno.', 'Citar representante'),
                  (%s, %s, 'Observación directa sin acuerdo adicional.', NULL),
                  (%s, %s, 'Seguimiento lúdico con docente titular.', 'Revisar avances viernes')
                """,
                (seguimiento_id, dece_pid, seguimiento_id, dece_pid, seguimiento_id, dece_pid),
            )

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Sofia', %s, '2022-06-15', 'sol', TRUE)
                RETURNING id
                """,
                (f"Paz{suffix}",),
            )
            alumno2_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno2_id, aula_id))
            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 2::SMALLINT, 1::SMALLINT,
                    'Caso prioritario pendiente de primera revisión.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno2_id, aula_id, doc_did),
            )
            seguimiento2_id = cur.fetchone()[1]
            conn.commit()

        openapi_paths = app.openapi()["paths"]
        assert "/api/dece/observaciones" in openapi_paths
        assert "get" in openapi_paths["/api/dece/observaciones"]
        assert "/api/dece/reportes/resumen" in openapi_paths
        assert "get" in openapi_paths["/api/dece/reportes/resumen"]

        with make_test_client(app) as client:
            # Sin autenticación -> 401
            assert client.get("/api/dece/observaciones").status_code == 401
            assert client.get("/api/dece/reportes/resumen").status_code == 401

            dece_hdr = _login_hdr(client, dece_email, pw, "DECE")
            doc_hdr = _login_hdr(client, doc_email, pw, "DOCENTE")

            # Rol distinto a DECE -> 403
            assert client.get("/api/dece/observaciones", headers=doc_hdr).status_code == 403
            assert client.get("/api/dece/reportes/resumen", headers=doc_hdr).status_code == 403

            # Observaciones: estructura JSON, tipos y paginación real
            obs_res = client.get(
                f"/api/dece/observaciones?page=1&pageSize=2&aulaId={aula_id}",
                headers=dece_hdr,
            )
            assert obs_res.status_code == 200
            obs_payload = obs_res.json()
            assert obs_payload["ok"] is True
            obs_data = obs_payload["data"]

            assert {
                "totalObservaciones",
                "conProximoPaso",
                "casosConObservaciones",
                "ultimos7Dias",
            } <= set(obs_data["kpis"])
            assert all(isinstance(v, int) for v in obs_data["kpis"].values())
            assert obs_data["kpis"]["totalObservaciones"] >= 3

            assert isinstance(obs_data["aulas"], list) and len(obs_data["aulas"]) >= 1
            assert {"id", "nombre", "nivel", "periodo_lectivo"} <= set(obs_data["aulas"][0])
            assert isinstance(obs_data["orientadores"], list) and len(obs_data["orientadores"]) >= 1
            assert {"id", "cargo", "nombre_completo"} <= set(obs_data["orientadores"][0])
            assert isinstance(obs_data["casosAbiertos"], list) and len(obs_data["casosAbiertos"]) >= 1
            assert {
                "id",
                "alumno_id",
                "estado",
                "alumno_nombres",
                "alumno_apellidos",
                "aula_nombre",
                "aula_nivel",
            } <= set(obs_data["casosAbiertos"][0])

            pag = obs_data["observaciones"]
            assert pag["total"] == 3
            assert pag["page"] == 1
            assert pag["pageSize"] == 2
            assert pag["totalPages"] == 2
            assert len(pag["items"]) == 2
            expected_item_keys = {
                "id",
                "seguimiento_id",
                "personal_dece_id",
                "nota_interna",
                "proximo_paso",
                "fecha_observacion",
                "autor_cargo",
                "autor_nombre",
                "caso_estado",
                "alumno_id",
                "alumno_nombres",
                "alumno_apellidos",
                "avatar_codigo",
                "aula_id",
                "aula_nombre",
                "aula_nivel",
            }
            assert expected_item_keys <= set(pag["items"][0])

            # Página 2 y recorte si page supera totalPages
            obs_p2 = client.get(
                f"/api/dece/observaciones?page=2&pageSize=2&aulaId={aula_id}",
                headers=dece_hdr,
            )
            assert obs_p2.status_code == 200
            assert len(obs_p2.json()["data"]["observaciones"]["items"]) == 1
            assert obs_p2.json()["data"]["observaciones"]["page"] == 2

            obs_over = client.get(
                f"/api/dece/observaciones?page=99&pageSize=2&aulaId={aula_id}",
                headers=dece_hdr,
            )
            assert obs_over.status_code == 200
            assert obs_over.json()["data"]["observaciones"]["page"] == 2

            # Filtros soloConProximoPaso, personalDeceId, search y estado
            obs_next = client.get(
                f"/api/dece/observaciones?aulaId={aula_id}&personalDeceId={dece_pid}"
                "&estado=EN_ACOMPANAMIENTO&soloConProximoPaso=true",
                headers=dece_hdr,
            )
            assert obs_next.status_code == 200
            assert obs_next.json()["data"]["observaciones"]["total"] == 2

            obs_search = client.get(
                f"/api/dece/observaciones?aulaId={aula_id}&search=lúdico",
                headers=dece_hdr,
            )
            assert obs_search.status_code == 200
            assert obs_search.json()["data"]["observaciones"]["total"] == 1

            # Sin resultados -> 200 sin errores
            obs_empty = client.get(
                "/api/dece/observaciones?search=SIN_COINCIDENCIA_XYZ_99999",
                headers=dece_hdr,
            )
            assert obs_empty.status_code == 200
            assert obs_empty.json()["data"]["observaciones"]["total"] == 0
            assert obs_empty.json()["data"]["observaciones"]["totalPages"] == 1
            assert obs_empty.json()["data"]["observaciones"]["items"] == []

            # Parámetros inválidos -> 400
            for bad_qs in (
                "aulaId=abc",
                "personalDeceId=0",
                "estado=INEXISTENTE",
                "fechaInicio=2026-99-99",
                "fechaInicio=2026-12-10&fechaFin=2026-12-01",
                "page=0",
                "pageSize=abc",
                "soloConProximoPaso=talvez",
            ):
                bad_res = client.get(f"/api/dece/observaciones?{bad_qs}", headers=dece_hdr)
                assert bad_res.status_code == 400

            # Reportes resumen: contrato JSON y filtros reales
            rep_res = client.get(
                "/api/dece/reportes/resumen?periodoLectivo=2098&nivel=Inicial%202",
                headers=dece_hdr,
            )
            assert rep_res.status_code == 200
            rep_payload = rep_res.json()
            assert rep_payload["ok"] is True
            rep_data = rep_payload["data"]

            assert "periodos" in rep_data["catalogos"]
            assert "niveles" in rep_data["catalogos"]
            assert "2098" in rep_data["catalogos"]["periodos"]

            assert {
                "totalCasos",
                "casosActivos",
                "pendienteRevision",
                "enAcompanamiento",
                "cerrados",
                "tasaCierrePorcentaje",
                "totalObservaciones",
                "promedioConductual",
            } <= set(rep_data["kpis"])
            assert rep_data["kpis"]["totalCasos"] == 2
            assert rep_data["kpis"]["pendienteRevision"] == 1
            assert rep_data["kpis"]["enAcompanamiento"] == 1
            assert rep_data["kpis"]["casosActivos"] == 2
            assert rep_data["kpis"]["totalObservaciones"] == 3
            assert isinstance(rep_data["kpis"]["promedioConductual"], (int, float))

            assert len(rep_data["porAula"]) == 1
            assert {
                "aula_nombre",
                "aula_nivel",
                "periodo_lectivo",
                "total_casos",
                "pendientes_revision",
                "en_acompanamiento",
                "cerrados",
                "total_observaciones",
                "promedio_puntaje",
            } <= set(rep_data["porAula"][0])

            assert len(rep_data["porCategoria"]) >= 1
            assert {
                "categoria_nombre",
                "total_registros_derivados",
                "alumnos_unicos",
                "promedio_puntaje",
            } <= set(rep_data["porCategoria"][0])

            assert len(rep_data["porOrientador"]) >= 1
            assert {
                "nombre_completo",
                "cargo",
                "casos_atendidos",
                "total_observaciones",
                "con_proximo_paso",
            } <= set(rep_data["porOrientador"][0])

            assert len(rep_data["casosPrioritarios"]) == 1
            assert {
                "id",
                "alumno_nombres",
                "alumno_apellidos",
                "aula_nombre",
                "fecha_apertura",
                "total_registros_marcados",
            } <= set(rep_data["casosPrioritarios"][0])
            assert rep_data["casosPrioritarios"][0]["id"] == seguimiento2_id

            # Reportes sin coincidencias -> 200 con listas vacías y promedioConductual None
            rep_empty = client.get(
                "/api/dece/reportes/resumen?nivel=NivelInexistenteXYZ",
                headers=dece_hdr,
            )
            assert rep_empty.status_code == 200
            empty_data = rep_empty.json()["data"]
            assert empty_data["porAula"] == []
            assert empty_data["casosPrioritarios"] == []
            assert empty_data["kpis"]["totalCasos"] == 0
            assert empty_data["kpis"]["tasaCierrePorcentaje"] == 0
            assert empty_data["kpis"]["promedioConductual"] is None

            # Fechas inválidas en reportes -> 400
            assert (
                client.get(
                    "/api/dece/reportes/resumen?fechaInicio=2026-12-10&fechaFin=2026-12-01",
                    headers=dece_hdr,
                ).status_code
                == 400
            )
            assert (
                client.get(
                    "/api/dece/reportes/resumen?fechaFin=fecha-mala",
                    headers=dece_hdr,
                ).status_code
                == 400
            )
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            for sid in [s for s in (seguimiento_id, seguimiento2_id) if s]:
                cur.execute(
                    "DELETE FROM observaciones_dece WHERE seguimiento_id = %s",
                    (sid,),
                )
                cur.execute("DELETE FROM seguimientos_dece WHERE id = %s", (sid,))
            for aid in [a for a in (alumno_id, alumno2_id) if a]:
                cur.execute("DELETE FROM registros_conducta WHERE alumno_id = %s", (aid,))
                cur.execute("DELETE FROM matriculas WHERE alumno_id = %s", (aid,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (aid,))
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
