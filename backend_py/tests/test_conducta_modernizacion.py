import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg.rows import dict_row

from app.api.routers import health as health_router
from app.core import database as core_database
from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.core.utils import generate_invitation_code
from app.main import create_app
from app.repositories import (
    admin_docente_repository,
    auth_repository,
    dece_repository,
    docente_repository,
    familia_infantil_repository,
)
from app.repositories.docente_repository import reset_conducta_capabilities_cache


class _RollbackTransaction(Exception):
    """Excepción interna para revertir toda la transacción aislada de prueba."""


@asynccontextmanager
async def _isolated_pg_session(conninfo: str) -> AsyncIterator[psycopg.AsyncConnection]:
    """Ejecuta toda la prueba sobre una sola transacción PostgreSQL con SAVEPOINTs.

    Garantiza que ningún registro de prueba quede persistido y evita requerir
    privilegios DELETE sobre tablas de auditoría/historial para el rol edupeque_app.
    """
    conn = await psycopg.AsyncConnection.connect(
        conninfo, autocommit=False, row_factory=dict_row
    )
    try:
        try:
            async with conn.transaction():
                @asynccontextmanager
                async def _savepoint_conn() -> AsyncIterator[psycopg.AsyncConnection]:
                    async with conn.transaction():
                        yield conn

                async def _savepoint_ping() -> bool:
                    async with _savepoint_conn() as c:
                        cur = await c.execute("SELECT 1 AS ok")
                        row = await cur.fetchone()
                        return bool(row and row.get("ok") == 1)

                with ExitStack() as stack:
                    for mod in (
                        core_database,
                        admin_docente_repository,
                        docente_repository,
                        familia_infantil_repository,
                    ):
                        stack.enter_context(patch.object(mod, "get_connection", _savepoint_conn))
                        stack.enter_context(patch.object(mod, "transaction", _savepoint_conn))
                    for mod in (auth_repository, dece_repository):
                        stack.enter_context(patch.object(mod, "get_connection", _savepoint_conn))
                    stack.enter_context(
                        patch.object(health_router, "test_connection", _savepoint_ping)
                    )
                    yield conn
                raise _RollbackTransaction()
        except _RollbackTransaction:
            pass
    finally:
        await conn.close()


def _has_migration_003(conninfo: str) -> bool:
    with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
              to_regclass('public.estados_conducta_aula') IS NOT NULL
              AND to_regclass('public.historial_estados_conducta_aula') IS NOT NULL
              AND EXISTS (
                SELECT 1 FROM pg_proc
                WHERE proname = 'sp_actualizar_estado_conducta_aula'
              )
            """
        )
        return bool(cur.fetchone()[0])


async def _login_cookie(
    client: httpx.AsyncClient, correo: str, password: str, rol: str
) -> dict[str, str]:
    client.cookies.clear()
    res = await client.post(
        "/api/auth/login",
        json={"correo": correo, "password": password, "rol": rol},
    )
    assert res.status_code == 200, res.text
    val = client.cookies.get(SESSION_COOKIE_NAME)
    assert val is not None
    client.cookies.clear()
    return {"Cookie": f"{SESSION_COOKIE_NAME}={val}"}


def _run_async(coro) -> None:
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(coro)


def test_docente_conducta_compatible_sin_http_500() -> None:
    """Verifica el flujo completo con aislamiento transaccional y rollback total."""
    reset_conducta_capabilities_cache()
    app = create_app()
    settings = get_settings()
    conninfo = build_conninfo(settings)
    has_003 = _has_migration_003(conninfo)
    suffix = int(time.time() * 1000)

    doc_email = f"compat.doc.{suffix}@edupeque.local"
    pw = f"CompatPass#{suffix}"

    async def _scenario() -> None:
        async with (
            _isolated_pg_session(conninfo) as conn,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://localhost:3000",
            ) as client,
        ):
            async with conn.cursor() as cur:
                await cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
                doc_rol = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                    VALUES (%s, %s, %s, 'Compat', 'Doc', TRUE) RETURNING id
                    """,
                    (doc_rol, doc_email, hash_password(pw, rounds=4)),
                )
                doc_uid = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO docentes (usuario_id, es_administrador, especialidad, activo)
                    VALUES (%s, FALSE, 'Inicial', TRUE) RETURNING id
                    """,
                    (doc_uid,),
                )
                doc_did = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                    VALUES (%s, 'Inicial 2', '2026', 10, TRUE) RETURNING id
                    """,
                    (f"Aula Compat {suffix}",),
                )
                aula_id = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO asignaciones_docente
                      (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                    VALUES (%s, %s, TRUE, CURRENT_DATE, TRUE)
                    """,
                    (doc_did, aula_id),
                )
                await cur.execute(
                    """
                    INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                    VALUES ('Elena', %s, '2021-06-01', 'menta', TRUE) RETURNING id
                    """,
                    (f"Compat{suffix}",),
                )
                al_id = (await cur.fetchone())["id"]
                await cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (al_id, aula_id))
                await cur.execute(
                    """
                    INSERT INTO categorias_conducta (nombre, descripcion, activa)
                    VALUES (%s, 'Temp', FALSE) RETURNING id
                    """,
                    (f"InactCompat{suffix}",),
                )
                fake_cat_id = (await cur.fetchone())["id"]

            assert (await client.get("/api/health")).status_code == 200
            hdr = await _login_cookie(client, doc_email, pw, "DOCENTE")

            panel = await client.get(f"/api/docente/panel?aulaId={aula_id}", headers=hdr)
            assert panel.status_code == 200, panel.text
            assert panel.json()["data"]["kpis"]["alumnosEnAula"] == 1

            alumnos = await client.get(f"/api/docente/alumnos?aulaId={aula_id}", headers=hdr)
            assert alumnos.status_code == 200, alumnos.text
            aulas_data = alumnos.json()["data"]["aulas"]
            assert any(a["id"] == aula_id and int(a["total_alumnos"]) == 1 for a in aulas_data)
            assert len(alumnos.json()["data"]["alumnos"]) == 1

            cats = await client.get("/api/docente/categorias", headers=hdr)
            assert cats.status_code == 200
            assert len(cats.json()["data"]["categorias"]) >= 3

            acomp = await client.get(
                f"/api/docente/seguimiento-acompanamiento?aulaId={aula_id}", headers=hdr
            )
            assert acomp.status_code == 200, acomp.text
            assert acomp.json()["data"]["seguimientoDiario"]["totalAlumnos"] == 1

            estado_get = await client.get(
                f"/api/docente/alumnos/{al_id}/estado-conducta?aulaId={aula_id}", headers=hdr
            )
            assert estado_get.status_code == 200, estado_get.text
            assert estado_get.json()["data"]["migracionPendiente"] is (not has_003)

            ind1 = await client.post(
                "/api/docente/conducta",
                headers=hdr,
                json={
                    "alumnoId": al_id,
                    "aulaId": aula_id,
                    "categoriaId": 1,
                    "puntaje": 4,
                    "observacion": "Participó ordenadamente en el aula.",
                    "requiereSeguimientoDece": False,
                },
            )
            assert ind1.status_code == 201, ind1.text
            ind1_dup = await client.post(
                "/api/docente/conducta",
                headers=hdr,
                json={
                    "alumnoId": al_id,
                    "aulaId": aula_id,
                    "categoriaId": 1,
                    "puntaje": 4,
                    "observacion": "Participó ordenadamente en el aula.",
                    "requiereSeguimientoDece": False,
                },
            )
            assert ind1_dup.status_code == 200
            assert ind1_dup.json()["data"]["duplicado"] is True

            int_ok = await client.post(
                "/api/docente/conducta/integral",
                headers=hdr,
                json={
                    "alumnoId": al_id,
                    "aulaId": aula_id,
                    "evaluaciones": [
                        {
                            "categoriaId": 2,
                            "puntaje": 5,
                            "observacion": "Ordenó sus materiales con autonomía.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": 3,
                            "puntaje": 2,
                            "observacion": "Requirió acompañamiento para calmarse.",
                            "requiereSeguimientoDece": True,
                        },
                    ],
                },
            )
            assert int_ok.status_code == 201, int_ok.text
            assert len(int_ok.json()["data"]["registros"]) == 2

            int_bad = await client.post(
                "/api/docente/conducta/integral",
                headers=hdr,
                json={
                    "alumnoId": al_id,
                    "aulaId": aula_id,
                    "evaluaciones": [
                        {
                            "categoriaId": 1,
                            "puntaje": 5,
                            "observacion": "Debe revertirse por categoría inactiva.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": fake_cat_id,
                            "puntaje": 3,
                            "observacion": "Categoría inactiva dispara error 400.",
                            "requiereSeguimientoDece": False,
                        },
                    ],
                },
            )
            assert int_bad.status_code == 400

            rec = await client.get(
                f"/api/docente/alumnos/{al_id}/conducta-reciente?aulaId={aula_id}",
                headers=hdr,
            )
            assert rec.status_code == 200
            assert len(rec.json()["data"]["registros"]) == 3

            hist = await client.get(f"/api/docente/alumnos/{al_id}/historial", headers=hdr)
            assert hist.status_code == 200
            assert hist.json()["data"]["kpis"]["registrosTotales"] == 3

            if not has_003:
                put_est = await client.put(
                    f"/api/docente/alumnos/{al_id}/estado-conducta",
                    headers=hdr,
                    json={
                        "aulaId": aula_id,
                        "estadoConducta": "ADECUADO",
                        "tipoAccion": "ACTUALIZADO",
                    },
                )
                assert put_est.status_code == 503

    _run_async(_scenario())


def test_conducta_individual_integral_transactional_state_and_acompanamiento() -> None:
    """Prueba completa post-003 con aislamiento transaccional sin requerir DELETE en edupeque_app."""
    reset_conducta_capabilities_cache()
    app = create_app()
    settings = get_settings()
    conninfo = build_conninfo(settings)
    if not _has_migration_003(conninfo):
        pytest.skip("Migración 003 pendiente de aplicar con usuario propietario postgres.")

    suffix = int(time.time() * 1000)
    doc1_email = f"mod.doc1.{suffix}@edupeque.local"
    doc2_email = f"mod.doc2.{suffix}@edupeque.local"
    dece_email = f"mod.dece.{suffix}@edupeque.local"
    fam_email = f"mod.fam.{suffix}@edupeque.local"
    pw = f"ModPass#{suffix}"

    async def _scenario() -> None:
        async with (
            _isolated_pg_session(conninfo) as conn,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://localhost:3000",
            ) as client,
        ):
            async with conn.cursor() as cur:
                await cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
                doc_rol = (await cur.fetchone())["id"]
                await cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
                dece_rol = (await cur.fetchone())["id"]

                doc1_did = doc2_did = None
                for correo, idx in ((doc1_email, 1), (doc2_email, 2)):
                    await cur.execute(
                        """
                        INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                        VALUES (%s, %s, %s, 'Doc', %s, TRUE) RETURNING id
                        """,
                        (doc_rol, correo, hash_password(pw, rounds=4), f"Mod{idx}_{suffix}"),
                    )
                    uid = (await cur.fetchone())["id"]
                    await cur.execute(
                        """
                        INSERT INTO docentes (usuario_id, es_administrador, especialidad, activo)
                        VALUES (%s, FALSE, 'Inicial', TRUE) RETURNING id
                        """,
                        (uid,),
                    )
                    did = (await cur.fetchone())["id"]
                    if idx == 1:
                        doc1_did = did
                    else:
                        doc2_did = did

                await cur.execute(
                    """
                    INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                    VALUES (%s, %s, %s, 'Dece', 'Mod', TRUE) RETURNING id
                    """,
                    (dece_rol, dece_email, hash_password(pw, rounds=4)),
                )
                dece_uid = (await cur.fetchone())["id"]
                await cur.execute(
                    "INSERT INTO personal_dece (usuario_id, activo) VALUES (%s, TRUE)",
                    (dece_uid,),
                )

                await cur.execute(
                    """
                    INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                    VALUES (%s, 'Inicial 2', '2026', 15, TRUE) RETURNING id
                    """,
                    (f"Aula Mod A {suffix}",),
                )
                aula_a_id = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                    VALUES (%s, 'Inicial 2', '2026', 15, TRUE) RETURNING id
                    """,
                    (f"Aula Mod B {suffix}",),
                )
                aula_b_id = (await cur.fetchone())["id"]

                await cur.execute(
                    """
                    INSERT INTO asignaciones_docente
                      (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                    VALUES (%s, %s, TRUE, CURRENT_DATE, TRUE)
                    """,
                    (doc1_did, aula_a_id),
                )
                await cur.execute(
                    """
                    INSERT INTO asignaciones_docente
                      (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                    VALUES (%s, %s, TRUE, CURRENT_DATE, TRUE)
                    """,
                    (doc2_did, aula_b_id),
                )

                await cur.execute(
                    """
                    INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                    VALUES ('Emilia', %s, '2021-04-12', 'menta', TRUE) RETURNING id
                    """,
                    (f"Castro{suffix}",),
                )
                al1_id = (await cur.fetchone())["id"]
                await cur.execute(
                    """
                    INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
                    VALUES ('Tomas', %s, '2021-09-22', 'cielo', TRUE) RETURNING id
                    """,
                    (f"Mora{suffix}",),
                )
                al2_id = (await cur.fetchone())["id"]

                await cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (al1_id, aula_a_id))
                await cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (al2_id, aula_a_id))
                await cur.execute(
                    """
                    CALL sp_registrar_conducta_y_derivacion(
                        %s, %s, %s, 1::SMALLINT, 4::SMALLINT,
                        'Registro de hace dos días conservado en historial.', FALSE,
                        %s::TIMESTAMPTZ, NULL, NULL
                    )
                    """,
                    (al1_id, aula_a_id, doc1_did, datetime.now(UTC) - timedelta(days=2)),
                )

                invite_code = generate_invitation_code()
                await cur.execute(
                    """
                    INSERT INTO codigos_invitacion
                      (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
                    VALUES (%s, %s, %s, 'ACTIVO', %s)
                    """,
                    (invite_code, al1_id, doc1_did, datetime.now(UTC) + timedelta(days=5)),
                )
                await cur.execute(
                    """
                    INSERT INTO categorias_conducta (nombre, descripcion, activa)
                    VALUES (%s, 'Temporal inactiva', FALSE) RETURNING id
                    """,
                    (f"Inactiva{suffix}",),
                )
                fake_cat_id = (await cur.fetchone())["id"]

            doc1_hdr = await _login_cookie(client, doc1_email, pw, "DOCENTE")
            doc2_hdr = await _login_cookie(client, doc2_email, pw, "DOCENTE")
            dece_hdr = await _login_cookie(client, dece_email, pw, "DECE")

            reg_html = await client.get("/pages/docente/registrar-conducta.html")
            assert reg_html.status_code == 200
            for marker in (
                'id="aulaSelect"',
                'id="stage1Section"',
                'id="stage2Section"',
                'id="stage3Section"',
                'id="accompanimentDrawer"',
                'id="btnReintentarCarga"',
                'id="tabModoIntegral"',
                'id="accompanimentList"',
                'id="btnActualizarEstado"',
                'id="btnMantenerEstado"',
            ):
                assert marker in reg_html.text

            alum_init = await client.get(f"/api/docente/alumnos?aulaId={aula_a_id}", headers=doc1_hdr)
            assert alum_init.status_code == 200
            aulas_list = alum_init.json()["data"]["aulas"]
            assert any(a["id"] == aula_a_id and int(a["total_alumnos"]) == 2 for a in aulas_list)
            assert len(alum_init.json()["data"]["alumnos"]) == 2

            indiv_key = str(uuid4())
            r_ind1 = await client.post(
                "/api/docente/conducta",
                headers=doc1_hdr,
                json={
                    "alumnoId": al1_id,
                    "aulaId": aula_a_id,
                    "categoriaId": 1,
                    "puntaje": 5,
                    "observacion": "Compartió sus materiales con todo su equipo.",
                    "requiereSeguimientoDece": False,
                    "idempotencyKey": indiv_key,
                },
            )
            assert r_ind1.status_code == 201
            assert r_ind1.json()["data"]["fechaRegistro"] is not None

            r_ind1_dup = await client.post(
                "/api/docente/conducta",
                headers=doc1_hdr,
                json={
                    "alumnoId": al1_id,
                    "aulaId": aula_a_id,
                    "categoriaId": 1,
                    "puntaje": 5,
                    "observacion": "Compartió sus materiales con todo su equipo.",
                    "requiereSeguimientoDece": False,
                    "idempotencyKey": indiv_key,
                },
            )
            assert r_ind1_dup.status_code == 200
            assert r_ind1_dup.json()["data"]["duplicado"] is True
            assert r_ind1_dup.json()["data"]["id"] == r_ind1.json()["data"]["id"]

            for cat_id, puntaje, texto in (
                (2, 4, "Guardó su mochila sin necesidad de recordatorio."),
                (3, 3, "Expresó frustración al perder un turno y se calmó."),
            ):
                resp = await client.post(
                    "/api/docente/conducta",
                    headers=doc1_hdr,
                    json={
                        "alumnoId": al1_id,
                        "aulaId": aula_a_id,
                        "categoriaId": cat_id,
                        "puntaje": puntaje,
                        "observacion": texto,
                        "requiereSeguimientoDece": False,
                    },
                )
                assert resp.status_code == 201

            int_key_3 = str(uuid4())
            r_int3 = await client.post(
                "/api/docente/conducta/integral",
                headers=doc1_hdr,
                json={
                    "alumnoId": al1_id,
                    "aulaId": aula_a_id,
                    "idempotencyKey": int_key_3,
                    "evaluaciones": [
                        {
                            "categoriaId": 1,
                            "puntaje": 5,
                            "observacion": "Ayudó a integrar a un compañero nuevo.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": 2,
                            "puntaje": 3,
                            "observacion": "Requiere apoyo leve al ordenar crayones.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": 3,
                            "puntaje": 2,
                            "observacion": "Se mostró ansiosa antes de la actividad grupal.",
                            "requiereSeguimientoDece": True,
                        },
                    ],
                },
            )
            assert r_int3.status_code == 201, r_int3.text
            assert r_int3.json()["data"]["sesionEvaluacionId"] is not None
            assert len(r_int3.json()["data"]["registros"]) == 3

            r_int3_dup = await client.post(
                "/api/docente/conducta/integral",
                headers=doc1_hdr,
                json={
                    "alumnoId": al1_id,
                    "aulaId": aula_a_id,
                    "idempotencyKey": int_key_3,
                    "evaluaciones": [
                        {
                            "categoriaId": 1,
                            "puntaje": 5,
                            "observacion": "Ayudó a integrar a un compañero nuevo.",
                            "requiereSeguimientoDece": False,
                        }
                    ],
                },
            )
            assert r_int3_dup.status_code == 200
            assert r_int3_dup.json()["data"]["duplicado"] is True

            r_int2 = await client.post(
                "/api/docente/conducta/integral",
                headers=doc1_hdr,
                json={
                    "alumnoId": al2_id,
                    "aulaId": aula_a_id,
                    "evaluaciones": [
                        {
                            "categoriaId": 1,
                            "puntaje": 4,
                            "observacion": "Participó con respeto en el círculo inicial.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": 3,
                            "puntaje": 5,
                            "observacion": "Mostró alegría y empatía durante la lectura.",
                            "requiereSeguimientoDece": False,
                        },
                    ],
                },
            )
            assert r_int2.status_code == 201
            assert len(r_int2.json()["data"]["registros"]) == 2

            cur = await conn.execute(
                "SELECT COUNT(*) AS total FROM registros_conducta WHERE alumno_id = %s",
                (al2_id,),
            )
            count_before_fail = (await cur.fetchone())["total"]

            fail_int = await client.post(
                "/api/docente/conducta/integral",
                headers=doc1_hdr,
                json={
                    "alumnoId": al2_id,
                    "aulaId": aula_a_id,
                    "evaluaciones": [
                        {
                            "categoriaId": 1,
                            "puntaje": 5,
                            "observacion": "Texto válido que debe revertirse por error.",
                            "requiereSeguimientoDece": False,
                        },
                        {
                            "categoriaId": fake_cat_id,
                            "puntaje": 3,
                            "observacion": "Categoría inactiva provoca rechazo atómico.",
                            "requiereSeguimientoDece": False,
                        },
                    ],
                },
            )
            assert fail_int.status_code == 400
            cur = await conn.execute(
                "SELECT COUNT(*) AS total FROM registros_conducta WHERE alumno_id = %s",
                (al2_id,),
            )
            assert (await cur.fetchone())["total"] == count_before_fail

            hist_res = await client.get(
                f"/api/docente/alumnos/{al1_id}/historial?page=1",
                headers=doc1_hdr,
            )
            assert hist_res.status_code == 200
            assert hist_res.json()["data"]["kpis"]["registrosTotales"] == 7

            upd_estado = await client.put(
                f"/api/docente/alumnos/{al1_id}/estado-conducta",
                headers=doc1_hdr,
                json={
                    "aulaId": aula_a_id,
                    "estadoConducta": "EN_OBSERVACION",
                    "tipoAccion": "ACTUALIZADO",
                    "motivo": "Seguimiento por episodio de ansiedad grupal.",
                },
            )
            assert upd_estado.status_code == 200
            est_data = upd_estado.json()["data"]
            assert est_data["estadoActual"]["estado_actual"] == "EN_OBSERVACION"
            assert len(est_data["historialEstados"]) == 1

            cur = await conn.execute(
                "SELECT COUNT(*) AS total FROM registros_conducta WHERE alumno_id = %s",
                (al2_id,),
            )
            al2_obs_before = (await cur.fetchone())["total"]

            mant_res = await client.put(
                f"/api/docente/alumnos/{al2_id}/estado-conducta",
                headers=doc1_hdr,
                json={
                    "aulaId": aula_a_id,
                    "estadoConducta": "ADECUADO",
                    "tipoAccion": "MANTENIDO",
                    "motivo": "Jornada estable sin cambios.",
                },
            )
            assert mant_res.status_code == 200
            assert mant_res.json()["data"]["estadoActual"]["ultimo_tipo_revision"] == "MANTENIDO"

            cur = await conn.execute(
                "SELECT COUNT(*) AS total FROM registros_conducta WHERE alumno_id = %s",
                (al2_id,),
            )
            assert (await cur.fetchone())["total"] == al2_obs_before

            acomp_res = await client.get(
                f"/api/docente/seguimiento-acompanamiento?aulaId={aula_a_id}",
                headers=doc1_hdr,
            )
            assert acomp_res.status_code == 200
            acomp_data = acomp_res.json()["data"]
            assert acomp_data["seguimientoDiario"]["estadoActualizadoHoy"] == 1
            assert acomp_data["seguimientoDiario"]["estadoMantenidoHoy"] == 1
            assert acomp_data["seguimientoDiario"]["conNuevasObservacionesHoy"] == 2
            assert any(a["alumno_id"] == al1_id for a in acomp_data["acompanamiento"])

            await conn.execute(
                """
                UPDATE estados_conducta_aula
                SET ultima_revision_jornada = CURRENT_DATE - INTERVAL '1 day'
                WHERE alumno_id = %s AND aula_id = %s
                """,
                (al1_id, aula_a_id),
            )
            est_next_day = await client.get(
                f"/api/docente/alumnos/{al1_id}/estado-conducta?aulaId={aula_a_id}",
                headers=doc1_hdr,
            )
            assert est_next_day.status_code == 200
            assert est_next_day.json()["data"]["estadoActual"]["estado_actual"] == "EN_OBSERVACION"

            await conn.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (al1_id, aula_b_id))
            upd_b = await client.put(
                f"/api/docente/alumnos/{al1_id}/estado-conducta",
                headers=doc2_hdr,
                json={
                    "aulaId": aula_b_id,
                    "estadoConducta": "DESTACADO",
                    "tipoAccion": "ACTUALIZADO",
                    "motivo": "Excelente adaptación en Aula B.",
                },
            )
            assert upd_b.status_code == 200
            assert upd_b.json()["data"]["estadoActual"]["estado_actual"] == "DESTACADO"

            cur = await conn.execute(
                """
                SELECT aula_id, estado_actual::text AS estado_actual
                FROM estados_conducta_aula
                WHERE alumno_id = %s
                """,
                (al1_id,),
            )
            states_by_aula = {r["aula_id"]: r["estado_actual"] for r in await cur.fetchall()}
            assert states_by_aula[aula_a_id] == "EN_OBSERVACION"
            assert states_by_aula[aula_b_id] == "DESTACADO"

            dece_panel = await client.get("/api/dece/panel", headers=dece_hdr)
            assert dece_panel.status_code == 200
            caso = next(
                (c for c in dece_panel.json()["data"]["casos"] if c["alumno_id"] == al1_id),
                None,
            )
            assert caso is not None

            obs_dece = await client.post(
                f"/api/dece/casos/{caso['id']}/observaciones",
                headers=dece_hdr,
                json={
                    "notaInterna": "SECRETO_DECE_CONFIDENCIAL_MOD",
                    "proximoPaso": "Entrevista familiar reservada.",
                },
            )
            assert obs_dece.status_code == 201

            fam_reg = await client.post(
                "/api/familia/registro",
                json={
                    "codigo": invite_code,
                    "nombres": "Valeria",
                    "apellidos": f"Castro{suffix}",
                    "correo": fam_email,
                    "password": pw,
                    "telefonoContacto": "0997776655",
                    "parentesco": "Madre",
                },
            )
            assert fam_reg.status_code == 201
            fam_cookie = client.cookies.get(SESSION_COOKIE_NAME)
            assert fam_cookie is not None
            fam_hdr = {"Cookie": f"{SESSION_COOKIE_NAME}={fam_cookie}"}
            client.cookies.clear()

            fam_resumen = await client.get(f"/api/familia/hijos/{al1_id}/resumen", headers=fam_hdr)
            assert fam_resumen.status_code == 200
            assert "SECRETO_DECE_CONFIDENCIAL_MOD" not in fam_resumen.text

            assert (
                await client.get(
                    f"/api/docente/seguimiento-acompanamiento?aulaId={aula_b_id}",
                    headers=doc1_hdr,
                )
            ).status_code == 403
            assert (
                await client.get(
                    f"/api/docente/alumnos/{al1_id}/conducta-reciente?aulaId={aula_b_id}",
                    headers=doc1_hdr,
                )
            ).status_code == 403

    _run_async(_scenario())
