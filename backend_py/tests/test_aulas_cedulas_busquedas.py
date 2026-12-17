import time

import psycopg
import pytest
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import SESSION_COOKIE_NAME, hash_password
from app.core.utils import is_valid_aula_code, is_valid_ec_cedula
from app.main import create_app
from app.schemas.docente import AlumnoCreateRequest, AulaPayloadRequest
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


def test_ec_cedula_and_numeric_aula_validation() -> None:
    assert is_valid_ec_cedula("1200010013") is True
    assert is_valid_ec_cedula("1200010019") is False
    assert is_valid_ec_cedula("9999999999") is False
    assert is_valid_ec_cedula("123") is False
    assert is_valid_ec_cedula(None) is True

    assert is_valid_aula_code("305") is True
    assert is_valid_aula_code("201") is True
    assert is_valid_aula_code("Aula Mariposa") is False
    assert is_valid_aula_code("AULA-303") is False

    with pytest.raises(ValidationError):
        AulaPayloadRequest(
            nombre="Aula Mariposa",
            nivel="Educación Inicial",
            curso="Inicial 1",
            paralelo="A",
            periodoLectivo="2026-2027",
        )

    with pytest.raises(ValidationError):
        AlumnoCreateRequest(
            nombres="Carlos",
            apellidos="Mendoza",
            cedula="1200010019",
            fechaNacimiento="2022-05-10",
        )


def test_database_integrity_numeric_aulas_and_completed_records() -> None:
    settings = get_settings()
    with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM aulas WHERE nombre !~ '^\\d{3,6}$'")
        assert cur.fetchone()[0] == 0

        cur.execute(
            """
            SELECT COUNT(*) FROM aulas
            WHERE curso IS NULL OR TRIM(curso) = ''
               OR paralelo IS NULL OR TRIM(paralelo) = ''
            """
        )
        assert cur.fetchone()[0] == 0

        cur.execute(
            """
            SELECT COUNT(*) FROM alumnos
            WHERE cedula IS NULL OR TRIM(cedula) = ''
               OR genero IS NULL OR TRIM(genero) = ''
               OR ciudad IS NULL OR TRIM(ciudad) = ''
            """
        )
        assert cur.fetchone()[0] == 0

        cur.execute("SELECT COUNT(*) FROM usuarios WHERE cedula IS NULL OR TRIM(cedula) = ''")
        assert cur.fetchone()[0] == 0

        cur.execute("SELECT COUNT(*) FROM alumnos WHERE activo = TRUE")
        assert cur.fetchone()[0] >= 600


def test_search_filters_and_pagination_across_modules() -> None:
    app = create_app()
    settings = get_settings()
    suffix = int(time.time() * 1000)

    admin_email = f"busq.adm.{suffix}@edupeque.local"
    dece_email = f"busq.dece.{suffix}@edupeque.local"
    pw = f"BusqPass#{suffix}"
    admin_uid = admin_did = dece_uid = dece_pid = None

    try:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            doc_rol = cur.fetchone()[0]
            cur.execute("SELECT id FROM roles WHERE codigo = 'DECE'")
            dece_rol = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Admin', 'Busq', TRUE) RETURNING id
                """,
                (doc_rol, admin_email, hash_password(pw, rounds=4)),
            )
            admin_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO docentes (usuario_id, es_administrador, activo)
                VALUES (%s, TRUE, TRUE) RETURNING id
                """,
                (admin_uid,),
            )
            admin_did = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'Orientador', 'Busq', TRUE) RETURNING id
                """,
                (dece_rol, dece_email, hash_password(pw, rounds=4)),
            )
            dece_uid = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO personal_dece (usuario_id, cargo, activo)
                VALUES (%s, 'Psicología', TRUE) RETURNING id
                """,
                (dece_uid,),
            )
            dece_pid = cur.fetchone()[0]

            # Obtener un alumno antiguo (id=1) y un aula activa (303) para pruebas reales
            cur.execute("SELECT id, nombres, apellidos, cedula FROM alumnos WHERE id = 1")
            al_old = cur.fetchone()
            assert al_old is not None
            old_cedula = al_old[3]

            cur.execute("SELECT id, nombre, curso, paralelo FROM aulas WHERE nombre = '303' LIMIT 1")
            aula_303 = cur.fetchone()
            assert aula_303 is not None

            # Asignar admin de prueba al aula 303 para probar /api/docente/panel
            cur.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, FALSE, CURRENT_DATE, TRUE)
                """,
                (admin_did, aula_303[0]),
            )
            conn.commit()

        with make_test_client(app) as client:
            adm_hdr = _login_hdr(client, admin_email, pw, "DOCENTE")
            dece_hdr = _login_hdr(client, dece_email, pw, "DECE")

            # 1. Admin: filtros, búsqueda por cédula antigua y paginación
            filt_res = client.get("/api/docente/admin/filtros", headers=adm_hdr)
            assert filt_res.status_code == 200
            assert "Inicial 1" in filt_res.json()["data"]["cursos"]

            al_search = client.get(
                f"/api/docente/admin/alumnos?search={old_cedula}&page=1&pageSize=10",
                headers=adm_hdr,
            )
            assert al_search.status_code == 200
            al_items = al_search.json()["data"]["alumnos"]
            assert any(a["id"] == 1 for a in al_items)
            assert al_search.json()["data"]["pagination"]["total"] >= 1

            # Búsqueda por código de aula y paralelo
            au_search = client.get(
                "/api/docente/admin/alumnos?curso=Inicial%202&paralelo=B&page=1&pageSize=10",
                headers=adm_hdr,
            )
            assert au_search.status_code == 200
            assert au_search.json()["data"]["pagination"]["total"] >= 25
            assert all(a["aula_nombre"] == "201" for a in au_search.json()["data"]["alumnos"])

            # Aulas paginadas
            aulas_res = client.get(
                "/api/docente/admin/aulas?search=305&page=1&pageSize=10", headers=adm_hdr
            )
            assert aulas_res.status_code == 200
            assert any(a["nombre"] == "305" for a in aulas_res.json()["data"]["aulas"])

            # 2. Docente: panel en todas las aulas asignadas y búsqueda por cédula
            panel_all = client.get(
                f"/api/docente/panel?aulaId=todas&search={old_cedula}&page=1",
                headers=adm_hdr,
            )
            assert panel_all.status_code == 200
            assert any(a["id"] == 1 for a in panel_all.json()["data"]["alumnos"]["items"])

            # Códigos con paginación y búsqueda (sin tocar la lógica de generación/validación)
            cod_res = client.get(
                "/api/docente/codigos?page=1&pageSize=5", headers=adm_hdr
            )
            assert cod_res.status_code == 200
            assert len(cod_res.json()["data"]["codigos"]) == 5
            assert cod_res.json()["data"]["pagination"]["total"] >= 600

            # 3. DECE: panel con búsqueda, filtro por curso y paginación + reportes
            dece_res = client.get(
                "/api/dece/panel?curso=Inicial%201&page=1&pageSize=10",
                headers=dece_hdr,
            )
            assert dece_res.status_code == 200
            dece_data = dece_res.json()["data"]
            assert dece_data["pagination"]["total"] >= 1
            assert all(c["aula_curso"] == "Inicial 1" for c in dece_data["casos"])

            rep_res = client.get("/api/dece/reportes", headers=dece_hdr)
            assert rep_res.status_code == 200
            assert all(
                r["aula_nombre"].isdigit() for r in rep_res.json()["data"]["reportes"]
            )
    finally:
        with psycopg.connect(build_conninfo(settings)) as conn, conn.cursor() as cur:
            for uid in [u for u in (admin_uid, dece_uid) if u]:
                cur.execute("DELETE FROM sessions WHERE sess::text LIKE %s", (f'%"id": {uid}%',))
            if admin_did:
                cur.execute("DELETE FROM asignaciones_docente WHERE docente_id = %s", (admin_did,))
                cur.execute("DELETE FROM docentes WHERE id = %s", (admin_did,))
            if dece_pid:
                cur.execute("DELETE FROM personal_dece WHERE id = %s", (dece_pid,))
            for uid in [u for u in (admin_uid, dece_uid) if u]:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
