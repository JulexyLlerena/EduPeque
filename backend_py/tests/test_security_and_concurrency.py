import asyncio
import sys
import time
from datetime import UTC, datetime, timedelta

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import hash_password
from app.core.utils import generate_invitation_code
from app.main import create_app
from tests.conftest import make_test_client


def test_sqli_payloads_and_strict_validation() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)
    email = f"sec.doc.{suffix}@edupeque.local"
    pw = f"SecPass#{suffix}"

    uid = did = aula_id = alumno_id = None
    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            rol_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Sec', 'Docente', TRUE) RETURNING id
                """,
                (rol_id, email, hash_password(pw, rounds=4)),
            )
            uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO docentes (usuario_id, es_administrador, activo)
                VALUES (%s, TRUE, TRUE) RETURNING id
                """,
                (uid,),
            )
            did = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 1', '2026', 5, TRUE) RETURNING id
                """,
                (f"Aula Sec {suffix}",),
            )
            aula_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO asignaciones_docente (docente_id, aula_id, fecha_asignacion)
                VALUES (%s, %s, CURRENT_DATE)
                """,
                (did, aula_id),
            )
            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, activo)
                VALUES ('Nora', %s, '2022-01-01', TRUE) RETURNING id
                """,
                (f"Sec{suffix}",),
            )
            alumno_id = cur.fetchone()[0]
            cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))
            conn.commit()

        with make_test_client(app) as client:
            assert (
                client.post(
                    "/api/auth/login",
                    json={"correo": email, "password": pw, "rol": "DOCENTE"},
                ).status_code
                == 200
            )

            # 1. SQLi en search no debe devolver filas ni causar error 500
            sqli_search = client.get(
                f"/api/docente/panel?aulaId={aula_id}"
                "&search=' OR '1'='1'; DROP TABLE usuarios;--"
            )
            assert sqli_search.status_code == 200
            assert sqli_search.json()["data"]["alumnos"]["items"] == []

            # 2. SQLi en parámetro de ruta -> 400
            assert client.get("/api/docente/alumnos/1 OR 1=1/historial").status_code == 400
            assert client.get("/api/docente/codigos/validar/'OR1=1--").status_code == 400

            # 3. Validaciones estrictas Pydantic -> 400 (no 422)
            assert (
                client.patch(
                    f"/api/docente/admin/aulas/{aula_id}/estado",
                    json={"activa": "false"},
                ).status_code
                == 400
            )
            assert (
                client.post(
                    "/api/docente/conducta",
                    json={
                        "alumnoId": alumno_id,
                        "categoriaId": 1,
                        "puntaje": 6,
                        "observacion": "Puntaje fuera de rango",
                    },
                ).status_code
                == 400
            )
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            if alumno_id:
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


def test_postgres_concurrency_procedures_constraints_and_triggers() -> None:
    settings = get_settings()
    conninfo = build_conninfo(settings)
    suffix = int(time.time() * 1000)

    aula_id = al1_id = al2_id = doc_uid = doc_did = None
    rep1_uid = rep1_id = rep2_uid = rep2_id = None
    codigo = generate_invitation_code()

    try:
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'REPRESENTANTE'")
            rep_rol = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Conc', 'Doc', TRUE) RETURNING id
                """,
                (
                    doc_rol,
                    f"concdoc.{suffix}@edupeque.local",
                    hash_password("Pass12345", rounds=4),
                ),
            )
            doc_uid = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO docentes (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                (doc_uid,),
            )
            doc_did = cur.fetchone()[0]

            for idx in (1, 2):
                cur.execute(
                    """
                    INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                    VALUES (%s, %s, %s, 'Conc', %s, TRUE) RETURNING id
                    """,
                    (
                        rep_rol,
                        f"concrep{idx}.{suffix}@edupeque.local",
                        hash_password("Pass12345", rounds=4),
                        f"Rep{idx}",
                    ),
                )
                ruid = cur.fetchone()[0]
                cur.execute(
                    "INSERT INTO representantes (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                    (ruid,),
                )
                rrid = cur.fetchone()[0]
                if idx == 1:
                    rep1_uid, rep1_id = ruid, rrid
                else:
                    rep2_uid, rep2_id = ruid, rrid

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 1', '2026', 1, TRUE) RETURNING id
                """,
                (f"Aula Conc {suffix}",),
            )
            aula_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, activo)
                VALUES ('Al1', %s, '2022-01-01', TRUE) RETURNING id
                """,
                (f"C{suffix}",),
            )
            al1_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, activo)
                VALUES ('Al2', %s, '2022-01-01', TRUE) RETURNING id
                """,
                (f"C{suffix}",),
            )
            al2_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO codigos_invitacion
                  (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
                VALUES (%s, %s, %s, 'ACTIVO', %s)
                """,
                (codigo, al1_id, doc_did, datetime.now(UTC) + timedelta(days=2)),
            )
            conn.commit()

        async def _run_concurrent_checks() -> None:
            async def enroll(al_id: int) -> str:
                try:
                    async with (
                        await psycopg.AsyncConnection.connect(conninfo) as aconn,
                        aconn.transaction(),
                    ):
                        await aconn.execute(
                            "CALL sp_matricular_alumno_seguro(%s, %s, NULL)",
                            (al_id, aula_id),
                        )
                    return "ok"
                except psycopg.errors.Error as exc:
                    return getattr(exc, "sqlstate", "err")

            # 1. Matrícula concurrente en aula con capacidad=1 -> 1 ok y 1 EP409
            r_enroll = await asyncio.gather(enroll(al1_id), enroll(al2_id))
            assert sorted(r_enroll) == ["EP409", "ok"]

            # 2. Derivaciones DECE concurrentes -> exactamente 1 seguimiento abierto
            async def derive(obs: str) -> None:
                async with (
                    await psycopg.AsyncConnection.connect(conninfo) as aconn,
                    aconn.transaction(),
                ):
                    await aconn.execute(
                        """
                        CALL sp_registrar_conducta_y_derivacion(
                            %s, %s, %s, 1::SMALLINT, 2::SMALLINT, %s, TRUE, NULL, NULL, NULL
                        )
                        """,
                        (al1_id, aula_id, doc_did, obs),
                    )

            await asyncio.gather(
                derive("Observación concurrente 1"), derive("Observación concurrente 2")
            )

            # 3. Canje concurrente del mismo código -> 1 ok y 1 EP409
            async def redeem(rep_id: int) -> str:
                try:
                    async with (
                        await psycopg.AsyncConnection.connect(conninfo) as aconn,
                        aconn.transaction(),
                    ):
                        await aconn.execute(
                            "CALL sp_vincular_representante_por_codigo(%s, %s, 'Madre', NULL, NULL)",
                            (rep_id, codigo),
                        )
                    return "ok"
                except psycopg.errors.Error as exc:
                    return getattr(exc, "sqlstate", "err")

            r_redeem = await asyncio.gather(redeem(rep1_id), redeem(rep2_id))
            assert sorted(r_redeem) == ["EP409", "ok"]

        if sys.platform == "win32":
            asyncio.run(_run_concurrent_checks(), loop_factory=asyncio.SelectorEventLoop)
        else:
            asyncio.run(_run_concurrent_checks())

        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FROM seguimientos_dece
                WHERE alumno_id = %s AND estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                """,
                (al1_id,),
            )
            assert cur.fetchone()[0] == 1

            cur.execute(
                "SELECT COUNT(*) FROM vinculaciones_familiares WHERE alumno_id = %s",
                (al1_id,),
            )
            assert cur.fetchone()[0] == 1
    finally:
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            for al_id in [a for a in (al1_id, al2_id) if a]:
                cur.execute("DELETE FROM vinculaciones_familiares WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM codigos_invitacion WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM seguimientos_dece WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM registros_conducta WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM matriculas WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (al_id,))
            if aula_id:
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            if doc_did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (doc_did,))
            if rep1_id:
                cur.execute("DELETE FROM representantes WHERE id = %s", (rep1_id,))
            if rep2_id:
                cur.execute("DELETE FROM representantes WHERE id = %s", (rep2_id,))
            for uid in [u for u in (doc_uid, rep1_uid, rep2_uid) if u]:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
