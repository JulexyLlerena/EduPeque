import time
from datetime import UTC, datetime, timedelta

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.core.utils import generate_invitation_code
from app.main import create_app
from tests.conftest import make_test_client


def _login_hdr(client, correo: str, password: str, rol: str) -> dict[str, str]:
    client.cookies.clear()
    res = client.post(
        "/api/auth/login",
        json={"correo": correo, "password": password, "rol": rol},
    )
    assert res.status_code == 200, res.text
    val = client.cookies.get(SESSION_COOKIE_NAME)
    assert val is not None
    client.cookies.clear()
    return {"Cookie": f"{SESSION_COOKIE_NAME}={val}"}


def test_admin_dece_and_docente_reports_and_dece_historial() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    admin_email = f"adm.int.{suffix}@edupeque.local"
    doc_email = f"doc.int.{suffix}@edupeque.local"
    new_dece_email = f"dece.new.{suffix}@edupeque.local"
    pw = f"IntPass#{suffix}"

    admin_uid = admin_did = doc_uid = doc_did = None
    aula1_id = aula2_id = alumno_id = seguimiento_id = None
    created_dece_uid = created_dece_pid = None

    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]

            for correo, es_admin in ((admin_email, True), (doc_email, False)):
                cur.execute(
                    """
                    INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                    VALUES (%s, %s, %s, 'Doc', %s, TRUE)
                    RETURNING id
                    """,
                    (doc_rol, correo, hash_password(pw, rounds=4), f"Test{suffix}"),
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
                if es_admin:
                    admin_uid, admin_did = uid, did
                else:
                    doc_uid, doc_did = uid, did

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 2', '2026', 10, TRUE)
                RETURNING id
                """,
                (f"Aula Reporte A {suffix}",),
            )
            aula1_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 1', '2026', 10, TRUE)
                RETURNING id
                """,
                (f"Aula Reporte B {suffix}",),
            )
            aula2_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, TRUE, CURRENT_DATE, TRUE)
                """,
                (doc_did, aula1_id),
            )

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Mateo', %s, '2021-06-15', 'menta', TRUE)
                RETURNING id
                """,
                (f"Ruiz{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula1_id))
            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 1::SMALLINT, 2::SMALLINT,
                    'Requiere acompañamiento grupal.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno_id, aula1_id, doc_did),
            )
            seguimiento_id = cur.fetchone()[1]
            conn.commit()

        with make_test_client(app) as client:
            admin_hdr = _login_hdr(client, admin_email, pw, "DOCENTE")
            doc_hdr = _login_hdr(client, doc_email, pw, "DOCENTE")

            # Docente normal no puede administrar personal DECE
            assert client.get("/api/docente/admin/dece", headers=doc_hdr).status_code == 403

            # Admin crea personal DECE
            create_dece = client.post(
                "/api/docente/admin/dece",
                headers=admin_hdr,
                json={
                    "nombres": "Valeria",
                    "apellidos": f"Mendez{suffix}",
                    "correo": new_dece_email,
                    "password": pw,
                    "cargo": "Psicóloga Educativa",
                },
            )
            assert create_dece.status_code == 201, create_dece.text
            created_dece = create_dece.json()["data"]["personalDece"]
            created_dece_pid = created_dece["id"]
            created_dece_uid = created_dece["usuario_id"]

            list_dece = client.get("/api/docente/admin/dece", headers=admin_hdr)
            assert list_dece.status_code == 200
            assert any(p["id"] == created_dece_pid for p in list_dece.json()["data"]["personalDece"])

            # La nueva cuenta DECE puede iniciar sesión y consultar el historial del caso
            dece_hdr = _login_hdr(client, new_dece_email, pw, "DECE")
            hist_res = client.get(
                f"/api/dece/casos/{seguimiento_id}/historial",
                headers=dece_hdr,
            )
            assert hist_res.status_code == 200
            hist_data = hist_res.json()["data"]
            assert hist_data["caso"]["id"] == seguimiento_id
            assert hist_data["kpis"]["registrosTotales"] >= 1
            assert len(hist_data["registros"]["items"]) >= 1

            # Docente solo ve sus aulas asignadas en /api/docente/reportes
            rep_res = client.get("/api/docente/reportes", headers=doc_hdr)
            assert rep_res.status_code == 200
            por_aula_ids = [item["id"] for item in rep_res.json()["data"]["porAula"]]
            assert aula1_id in por_aula_ids
            assert aula2_id not in por_aula_ids
            cat_rows = rep_res.json()["data"]["porCategoria"]
            assert len(cat_rows) >= 1

            # Admin desactiva personal DECE y queda bloqueado para iniciar sesión
            toggle_res = client.patch(
                f"/api/docente/admin/dece/{created_dece_pid}/estado",
                headers=admin_hdr,
                json={"activo": False},
            )
            assert toggle_res.status_code == 200
            assert toggle_res.json()["data"]["personalDece"]["dece_activo"] is False

            client.cookies.clear()
            blocked_login = client.post(
                "/api/auth/login",
                json={"correo": new_dece_email, "password": pw, "rol": "DECE"},
            )
            assert blocked_login.status_code == 401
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
            if aula1_id:
                cur.execute("DELETE FROM asignaciones_docente WHERE aula_id = %s", (aula1_id,))
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula1_id,))
            if aula2_id:
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula2_id,))
            for uid in [u for u in (admin_uid, doc_uid, created_dece_uid) if u]:
                cur.execute("DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',))
            if created_dece_pid:
                cur.execute("DELETE FROM personal_dece WHERE id = %s", (created_dece_pid,))
            for did in [d for d in (admin_did, doc_did) if d]:
                cur.execute("DELETE FROM docentes WHERE id = %s", (did,))
            for uid in [u for u in (admin_uid, doc_uid, created_dece_uid) if u]:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()


def test_public_family_onboarding_reports_and_badge_triggers() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    doc_email = f"doc.onb.{suffix}@edupeque.local"
    fam_email = f"fam.onb.{suffix}@edupeque.local"
    pw = f"Onboard#{suffix}"
    invite_code = generate_invitation_code()
    bad_code = "ZZZZ9999"

    doc_uid = doc_did = dece_uid = dece_pid = None
    aula_id = alumno_id = seguimiento_id = None
    reg_uid = reg_rep_id = None

    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
            dece_rol = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Carolina', 'Docente', TRUE)
                RETURNING id
                """,
                (doc_rol, doc_email, hash_password(pw, rounds=4)),
            )
            doc_uid = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO docentes (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                (doc_uid,),
            )
            doc_did = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Marco', 'DECE', TRUE)
                RETURNING id
                """,
                (dece_rol, f"dece.onb.{suffix}@edupeque.local", hash_password(pw, rounds=4)),
            )
            dece_uid = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO personal_dece (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                (dece_uid,),
            )
            dece_pid = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 2', '2026', 15, TRUE)
                RETURNING id
                """,
                (f"Aula Familia {suffix}",),
            )
            aula_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, TRUE, CURRENT_DATE, TRUE)
                """,
                (doc_did, aula_id),
            )

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Sofia', %s, '2021-08-20', 'sol', TRUE)
                RETURNING id
                """,
                (f"Luna{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))

            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 1::SMALLINT, 5::SMALLINT,
                    'Ayudó con entusiasmo en la ronda.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno_id, aula_id, doc_did),
            )
            seguimiento_id = cur.fetchone()[1]
            cur.execute(
                """
                INSERT INTO observaciones_dece
                  (seguimiento_id, personal_dece_id, nota_interna, proximo_paso)
                VALUES (%s, %s, 'PRIVADO_SOLO_DECE_NO_EXPONER', 'SEGUIMIENTO_PRIVADO')
                """,
                (seguimiento_id, dece_pid),
            )

            cur.execute(
                """
                INSERT INTO codigos_invitacion
                  (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
                VALUES (%s, %s, %s, 'ACTIVO', %s)
                """,
                (invite_code, alumno_id, doc_did, datetime.now(UTC) + timedelta(days=5)),
            )

            # Obtener 3 misiones del catálogo creado en migración 002
            cur.execute(
                """
                SELECT id FROM actividades_educativas
                WHERE tipo = 'MISION_INFANTIL' AND activa = TRUE
                ORDER BY id ASC LIMIT 3
                """
            )
            mision_ids = [row[0] for row in cur.fetchall()]
            assert len(mision_ids) >= 3
            conn.commit()

        with make_test_client(app) as client:
            # 1. Validación pública previa al registro
            pub_val = client.get(f"/api/familia/registro/validar/{invite_code}")
            assert pub_val.status_code == 200
            assert pub_val.json()["data"]["valido"] is True

            # 2. Registro atómico falla con código inexistente y hace rollback completo
            bad_reg = client.post(
                "/api/familia/registro",
                json={
                    "codigo": bad_code,
                    "nombres": "Persona",
                    "apellidos": "Fallida",
                    "correo": fam_email,
                    "password": pw,
                    "telefonoContacto": "0998887766",
                    "parentesco": "Madre",
                },
            )
            assert bad_reg.status_code == 404
            with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
                cur.execute("SELECT id FROM usuarios WHERE correo = %s", (fam_email,))
                assert cur.fetchone() is None

            # 3. Registro público exitoso crea usuario, vinculación y sesión automática
            good_reg = client.post(
                "/api/familia/registro",
                json={
                    "codigo": invite_code,
                    "nombres": "Andrea",
                    "apellidos": f"Luna{suffix}",
                    "correo": fam_email,
                    "password": pw,
                    "telefonoContacto": "0998887766",
                    "parentesco": "Madre",
                },
            )
            assert good_reg.status_code == 201, good_reg.text
            reg_data = good_reg.json()["data"]
            reg_uid = reg_data["user"]["id"]
            assert reg_data["alumnoId"] == alumno_id
            sid_cookie = client.cookies.get(SESSION_COOKIE_NAME)
            assert sid_cookie is not None
            fam_hdr = {"Cookie": f"{SESSION_COOKIE_NAME}={sid_cookie}"}
            client.cookies.clear()

            # 4. Categorías, resumen mensual, docente_nombre y reporte CSV/JSON sin filtración DECE
            cats = client.get("/api/familia/categorias", headers=fam_hdr)
            assert cats.status_code == 200
            assert len(cats.json()["data"]["categorias"]) >= 1

            mes_actual = datetime.now(UTC).strftime("%Y-%m")
            resumen = client.get(
                f"/api/familia/hijos/{alumno_id}/resumen?mes={mes_actual}",
                headers=fam_hdr,
            )
            assert resumen.status_code == 200
            resumen_data = resumen.json()["data"]
            assert resumen_data["alumno"]["docente_nombre"] == "Carolina Docente"
            assert resumen_data["fortaleza"] is not None
            assert len(resumen_data["habitosCasa"]) >= 1
            assert "PRIVADO_SOLO_DECE_NO_EXPONER" not in resumen.text

            rep_json = client.get(
                f"/api/familia/hijos/{alumno_id}/reporte?formato=json",
                headers=fam_hdr,
            )
            assert rep_json.status_code == 200
            assert "PRIVADO_SOLO_DECE_NO_EXPONER" not in rep_json.text

            rep_csv = client.get(
                f"/api/familia/hijos/{alumno_id}/reporte?formato=csv",
                headers=fam_hdr,
            )
            assert rep_csv.status_code == 200
            assert "text/csv" in rep_csv.headers.get("content-type", "")
            assert "Fecha,Categoria,Puntaje,Observacion,Docente" in rep_csv.text
            assert "PRIVADO_SOLO_DECE_NO_EXPONER" not in rep_csv.text

            # 5. Flujo infantil completo: iniciar misión -> completar -> triggers desbloquean insignias
            iniciar = client.post(
                f"/api/infantil/alumnos/{alumno_id}/misiones/{mision_ids[0]}/iniciar",
                headers=fam_hdr,
            )
            assert iniciar.status_code == 200
            assert iniciar.json()["data"]["estado"] == "EN_PROGRESO"

            comp1 = client.post(
                f"/api/infantil/alumnos/{alumno_id}/misiones/{mision_ids[0]}/completar",
                headers=fam_hdr,
            )
            assert comp1.status_code == 200
            codes1 = {ins["codigo"] for ins in comp1.json()["data"]["insignias"]}
            assert "GRAN_COMPANERO" in codes1

            comp2 = client.post(
                f"/api/infantil/alumnos/{alumno_id}/misiones/{mision_ids[1]}/completar",
                headers=fam_hdr,
            )
            assert comp2.status_code == 200
            comp3 = client.post(
                f"/api/infantil/alumnos/{alumno_id}/misiones/{mision_ids[2]}/completar",
                headers=fam_hdr,
            )
            assert comp3.status_code == 200
            codes3_mis = {ins["codigo"] for ins in comp3.json()["data"]["insignias"]}
            assert "CORAZON_AMABLE" in codes3_mis

            # 6. Juego del bosque desbloquea EXPLORADOR_BOSQUE y aparece en el historial de juegos
            juego_post = client.post(
                f"/api/infantil/alumnos/{alumno_id}/juegos/resultados",
                headers=fam_hdr,
                json={
                    "juegoCodigo": "BOSQUE_PAREJAS",
                    "parejasEncontradas": 6,
                    "intentosTotales": 9,
                    "estrellas": 3,
                    "completado": True,
                    "puntosOtorgados": 20,
                },
            )
            assert juego_post.status_code == 201
            codes3 = {ins["codigo"] for ins in juego_post.json()["data"]["insignias"]}
            assert "EXPLORADOR_BOSQUE" in codes3

            juegos_hist = client.get(
                f"/api/infantil/alumnos/{alumno_id}/juegos/resultados",
                headers=fam_hdr,
            )
            assert juegos_hist.status_code == 200
            assert len(juegos_hist.json()["data"]["resultados"]) == 1
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            if reg_uid:
                cur.execute(
                    "SELECT id FROM representantes WHERE usuario_id = %s",
                    (reg_uid,),
                )
                row = cur.fetchone()
                reg_rep_id = row[0] if row else None
            if alumno_id:
                cur.execute("DELETE FROM insignias_alumno WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM resultados_juegos WHERE alumno_id = %s", (alumno_id,))
                cur.execute(
                    "DELETE FROM progreso_actividades_alumno WHERE alumno_id = %s",
                    (alumno_id,),
                )
                cur.execute(
                    "DELETE FROM vinculaciones_familiares WHERE alumno_id = %s",
                    (alumno_id,),
                )
                cur.execute("DELETE FROM codigos_invitacion WHERE alumno_id = %s", (alumno_id,))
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
                cur.execute("DELETE FROM asignaciones_docente WHERE aula_id = %s", (aula_id,))
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            for uid in [u for u in (reg_uid, doc_uid, dece_uid) if u]:
                cur.execute("DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',))
            if reg_rep_id:
                cur.execute("DELETE FROM representantes WHERE id = %s", (reg_rep_id,))
            if doc_did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (doc_did,))
            if dece_pid:
                cur.execute("DELETE FROM personal_dece WHERE id = %s", (dece_pid,))
            for uid in [u for u in (reg_uid, doc_uid, dece_uid) if u]:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
