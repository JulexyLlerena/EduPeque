import time
from datetime import UTC, datetime, timedelta

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.core.utils import generate_invitation_code
from app.main import create_app
from tests.conftest import make_test_client


def _login_fam(client, correo: str, password: str) -> dict[str, str]:
    client.cookies.clear()
    res = client.post(
        "/api/auth/login",
        json={"correo": correo, "password": password, "rol": "REPRESENTANTE"},
    )
    assert res.status_code == 200
    val = client.cookies.get(SESSION_COOKIE_NAME)
    assert val is not None
    client.cookies.clear()
    return {"Cookie": f"{SESSION_COOKIE_NAME}={val}"}


def test_familia_privacy_and_infantil_endpoints() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    rep1_email = f"rep1.{suffix}@edupeque.local"
    rep2_email = f"rep2.{suffix}@edupeque.local"
    pw = f"FamPass#{suffix}"
    invite_code = generate_invitation_code()

    rep1_uid = rep1_id = rep2_uid = rep2_id = None
    doc_uid = doc_did = dece_uid = dece_pid = None
    aula_id = alumno_id = seguimiento_id = mision_id = None

    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'REPRESENTANTE'")
            rep_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
            dece_rol = cur.fetchone()[0]

            for correo, target in ((rep1_email, 1), (rep2_email, 2)):
                cur.execute(
                    """
                    INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                    VALUES (%s, %s, %s, 'Familia', %s, TRUE)
                    RETURNING id
                    """,
                    (rep_rol, correo, hash_password(pw, rounds=4), f"Test{target}"),
                )
                uid = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO representantes (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                    (uid,),
                )
                rid = cur.fetchone()[0]
                if target == 1:
                    rep1_uid, rep1_id = uid, rid
                else:
                    rep2_uid, rep2_id = uid, rid

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Doc', 'Fam', TRUE) RETURNING id
                """,
                (doc_rol, f"docfam.{suffix}@edupeque.local", hash_password(pw, rounds=4)),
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
                VALUES (%s, %s, %s, 'Dece', 'Fam', TRUE) RETURNING id
                """,
                (dece_rol, f"decefam.{suffix}@edupeque.local", hash_password(pw, rounds=4)),
            )
            dece_uid = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO personal_dece (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                (dece_uid,),
            )
            dece_pid = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, activa)
                VALUES (%s, 'Inicial 2', '2026', TRUE) RETURNING id
                """,
                (f"Aula Fam {suffix}",),
            )
            aula_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                VALUES ('Elena', %s, '2021-10-12', 'menta', TRUE) RETURNING id
                """,
                (f"Paz{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))

            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s, %s, %s, 1::SMALLINT, 4::SMALLINT,
                    'Compartió su merienda en clase.', TRUE, NULL, NULL, NULL
                )
                """,
                (alumno_id, aula_id, doc_did),
            )
            seguimiento_id = cur.fetchone()[1]
            cur.execute(
                """
                INSERT INTO observaciones_dece
                  (seguimiento_id, personal_dece_id, nota_interna, proximo_paso)
                VALUES (%s, %s, 'NOTA_CONFIDENCIAL_SOLO_DECE', 'PASO_SECRETO_DECE')
                """,
                (seguimiento_id, dece_pid),
            )

            cur.execute(
                """
                INSERT INTO codigos_invitacion
                  (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
                VALUES (%s, %s, %s, 'ACTIVO', %s)
                """,
                (invite_code, alumno_id, doc_did, datetime.now(UTC) + timedelta(days=3)),
            )

            cur.execute(
                """
                INSERT INTO actividades_educativas
                  (categoria_id, tipo, titulo, descripcion, puntos_recompensa, activa)
                VALUES (1, 'MISION_INFANTIL', %s, 'Misión de prueba', 15, TRUE)
                RETURNING id
                """,
                (f"Mision {suffix}",),
            )
            mision_id = cur.fetchone()[0]
            conn.commit()

        with make_test_client(app) as client:
            fam1_hdr = _login_fam(client, rep1_email, pw)
            fam2_hdr = _login_fam(client, rep2_email, pw)

            val_res = client.get(
                f"/api/familia/codigos/validar/{invite_code}", headers=fam1_hdr
            )
            assert val_res.status_code == 200

            link_res = client.post(
                "/api/familia/vincular",
                headers=fam1_hdr,
                json={"codigo": invite_code, "parentesco": "Madre"},
            )
            assert link_res.status_code == 201
            assert link_res.json()["data"]["alumnoId"] == alumno_id

            # fam2 NO puede reutilizar el mismo código (409) ni ver al hijo de fam1 (403)
            assert (
                client.post(
                    "/api/familia/vincular", headers=fam2_hdr, json={"codigo": invite_code}
                ).status_code
                == 409
            )
            assert (
                client.get(
                    f"/api/familia/hijos/{alumno_id}/resumen", headers=fam2_hdr
                ).status_code
                == 403
            )
            assert (
                client.get(
                    f"/api/infantil/alumnos/{alumno_id}/aventura", headers=fam2_hdr
                ).status_code
                == 403
            )

            # Resumen e historial familiar: cero exposición de observaciones_dece o flags DECE
            resumen_res = client.get(
                f"/api/familia/hijos/{alumno_id}/resumen", headers=fam1_hdr
            )
            assert resumen_res.status_code == 200
            assert "NOTA_CONFIDENCIAL_SOLO_DECE" not in resumen_res.text

            hist_res = client.get(
                f"/api/familia/hijos/{alumno_id}/historial", headers=fam1_hdr
            )
            assert hist_res.status_code == 200
            assert "NOTA_CONFIDENCIAL_SOLO_DECE" not in hist_res.text
            item = hist_res.json()["data"]["registros"]["items"][0]
            assert "requiere_seguimiento_dece" not in item

            # Módulo Infantil: aventura, cambio de avatar, misión (dispara trigger) y juego
            av_res = client.get(
                f"/api/infantil/alumnos/{alumno_id}/aventura", headers=fam1_hdr
            )
            assert av_res.status_code == 200

            upd_avatar = client.patch(
                f"/api/infantil/alumnos/{alumno_id}/avatar",
                headers=fam1_hdr,
                json={"avatarCodigo": "lila"},
            )
            assert upd_avatar.status_code == 200
            assert upd_avatar.json()["data"]["alumno"]["avatar_codigo"] == "lila"

            mis_res = client.post(
                f"/api/infantil/alumnos/{alumno_id}/misiones/{mision_id}/completar",
                headers=fam1_hdr,
            )
            assert mis_res.status_code == 200
            assert mis_res.json()["data"]["fechaCompletado"] is not None
            assert mis_res.json()["data"]["puntosAventura"] == 15

            juego_res = client.post(
                f"/api/infantil/alumnos/{alumno_id}/juegos/resultados",
                headers=fam1_hdr,
                json={
                    "juegoCodigo": "BOSQUE_PAREJAS",
                    "parejasEncontradas": 3,
                    "intentosTotales": 5,
                    "estrellas": 3,
                    "completado": True,
                    "puntosOtorgados": 10,
                },
            )
            assert juego_res.status_code == 201
            assert juego_res.json()["data"]["puntosAventura"] == 25
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            if alumno_id:
                cur.execute("DELETE FROM insignias_alumno WHERE alumno_id = %s", (alumno_id,))
                cur.execute("DELETE FROM resultados_juegos WHERE alumno_id = %s", (alumno_id,))
                cur.execute(
                    "DELETE FROM progreso_actividades_alumno WHERE alumno_id = %s",
                    (alumno_id,),
                )
                cur.execute(
                    "DELETE FROM vinculaciones_familiares WHERE alumno_id = %s", (alumno_id,)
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
            if mision_id:
                cur.execute("DELETE FROM actividades_educativas WHERE id = %s", (mision_id,))
            if aula_id:
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            for uid in [u for u in (rep1_uid, rep2_uid, doc_uid, dece_uid) if u]:
                cur.execute(
                    "DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',)
                )
            if rep1_id:
                cur.execute("DELETE FROM representantes WHERE id = %s", (rep1_id,))
            if rep2_id:
                cur.execute("DELETE FROM representantes WHERE id = %s", (rep2_id,))
            if doc_did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (doc_did,))
            if dece_pid:
                cur.execute("DELETE FROM personal_dece WHERE id = %s", (dece_pid,))
            for uid in [u for u in (rep1_uid, rep2_uid, doc_uid, dece_uid) if u]:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
