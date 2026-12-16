import time
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import hash_password
from app.core.utils import generate_invitation_code


def test_all_postgresql_functions_triggers_and_constraints() -> None:
    conninfo = build_conninfo(get_settings())
    suffix = int(time.time() * 1000)

    uid = did = aula_id = al_id = cod_id = seg_id = act_id = prog_id = res_id = None
    try:
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            # 1. Verificar fn_calcular_edad_alumno
            cur.execute("SELECT fn_calcular_edad_alumno((CURRENT_DATE - INTERVAL '4 years')::DATE)")
            assert cur.fetchone()[0] == 4

            # 2. Triggers trg_usuarios_updated_at, trg_aulas_updated_at y trg_alumnos_updated_at
            cur.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE'")
            rol_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
                VALUES (%s, %s, %s, 'PgObj', 'Test', TRUE)
                RETURNING id, updated_at
                """,
                (rol_id, f"pgobj.{suffix}@edupeque.local", hash_password("Pass1234", rounds=4)),
            )
            uid, u_upd1 = cur.fetchone()
            cur.execute(
                "INSERT INTO docentes (usuario_id, activo) VALUES (%s, TRUE) RETURNING id",
                (uid,),
            )
            did = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
                VALUES (%s, 'Inicial 1', '2026', 5, TRUE)
                RETURNING id, updated_at
                """,
                (f"Aula Obj {suffix}",),
            )
            aula_id, au_upd1 = cur.fetchone()

            cur.execute(
                """
                INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, activo)
                VALUES ('Obj', %s, '2022-05-01', TRUE)
                RETURNING id, updated_at
                """,
                (f"Alumno{suffix}",),
            )
            al_id, al_upd1 = cur.fetchone()
            conn.commit()

            time.sleep(0.03)
            cur.execute(
                "UPDATE usuarios SET nombres = 'PgObj2' WHERE id = %s RETURNING updated_at",
                (uid,),
            )
            assert cur.fetchone()[0] > u_upd1
            cur.execute(
                "UPDATE aulas SET nivel = 'Inicial 2' WHERE id = %s RETURNING updated_at",
                (aula_id,),
            )
            assert cur.fetchone()[0] > au_upd1
            cur.execute(
                "UPDATE alumnos SET avatar_codigo = 'sol' WHERE id = %s RETURNING updated_at",
                (al_id,),
            )
            assert cur.fetchone()[0] > al_upd1
            conn.commit()

            # 3. Restricción CHECK chk_codigos_expiracion_valida y fn_expirar_codigos_vencidos
            with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                cur.execute(
                    """
                    INSERT INTO codigos_invitacion
                      (codigo, alumno_id, generado_por_docente_id, estado,
                       created_at, fecha_expiracion)
                    VALUES (%s, %s, %s, 'ACTIVO', NOW(), NOW() - INTERVAL '1 hour')
                    """,
                    (generate_invitation_code(), al_id, did),
                )

            cur.execute(
                """
                INSERT INTO codigos_invitacion
                  (codigo, alumno_id, generado_por_docente_id, estado,
                   created_at, fecha_expiracion)
                VALUES (%s, %s, %s, 'ACTIVO', %s, %s)
                RETURNING id
                """,
                (
                    generate_invitation_code(),
                    al_id,
                    did,
                    datetime.now(UTC) - timedelta(days=2),
                    datetime.now(UTC) - timedelta(minutes=5),
                ),
            )
            cod_id = cur.fetchone()[0]
            cur.execute("SELECT fn_expirar_codigos_vencidos()")
            assert cur.fetchone()[0] >= 1
            cur.execute("SELECT estado FROM codigos_invitacion WHERE id = %s", (cod_id,))
            assert cur.fetchone()[0] == "VENCIDO"

            # 4. chk_registros_puntaje y uq_seguimientos_dece_alumno_activo
            with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                cur.execute(
                    """
                    INSERT INTO registros_conducta
                      (alumno_id, aula_id, docente_id, categoria_id, puntaje, observacion)
                    VALUES (%s, %s, %s, 1, 9, 'Puntaje inválido')
                    """,
                    (al_id, aula_id, did),
                )

            cur.execute(
                """
                INSERT INTO seguimientos_dece (alumno_id, estado)
                VALUES (%s, 'PENDIENTE_REVISION')
                RETURNING id, fecha_actualizacion
                """,
                (al_id,),
            )
            seg_id, seg_upd1 = cur.fetchone()
            with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
                cur.execute(
                    """
                    INSERT INTO seguimientos_dece (alumno_id, estado)
                    VALUES (%s, 'EN_ACOMPANAMIENTO')
                    """,
                    (al_id,),
                )

            conn.commit()
            time.sleep(0.03)
            cur.execute(
                """
                UPDATE seguimientos_dece
                SET estado = 'EN_ACOMPANAMIENTO'
                WHERE id = %s
                RETURNING fecha_actualizacion
                """,
                (seg_id,),
            )
            assert cur.fetchone()[0] > seg_upd1

            # 5. Trigger trg_progreso_actividad_completado y chk_resultados_juegos_estrellas
            cur.execute(
                """
                INSERT INTO actividades_educativas (categoria_id, tipo, titulo, descripcion)
                VALUES (1, 'MISION_INFANTIL', %s, 'Test')
                RETURNING id
                """,
                (f"ActObj {suffix}",),
            )
            act_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'COMPLETADA', CURRENT_DATE)
                RETURNING id, fecha_completado
                """,
                (al_id, act_id),
            )
            prog_id, fecha_comp = cur.fetchone()
            assert fecha_comp is not None

            cur.execute("SELECT id FROM juegos WHERE codigo = 'BOSQUE_PAREJAS' LIMIT 1")
            juego_id = cur.fetchone()[0]
            with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                cur.execute(
                    """
                    INSERT INTO resultados_juegos
                      (alumno_id, juego_id, parejas_encontradas, estrellas)
                    VALUES (%s, %s, 3, 5)
                    """,
                    (al_id, juego_id),
                )
            cur.execute(
                """
                INSERT INTO resultados_juegos
                  (alumno_id, juego_id, parejas_encontradas, estrellas)
                VALUES (%s, %s, 3, 3)
                RETURNING id
                """,
                (al_id, juego_id),
            )
            res_id = cur.fetchone()[0]
            conn.commit()
    finally:
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            if res_id:
                cur.execute("DELETE FROM resultados_juegos WHERE id = %s", (res_id,))
            if prog_id:
                cur.execute("DELETE FROM progreso_actividades_alumno WHERE id = %s", (prog_id,))
            if act_id:
                cur.execute("DELETE FROM actividades_educativas WHERE id = %s", (act_id,))
            if seg_id:
                cur.execute("DELETE FROM seguimientos_dece WHERE id = %s", (seg_id,))
            if cod_id:
                cur.execute("DELETE FROM codigos_invitacion WHERE id = %s", (cod_id,))
            if al_id:
                cur.execute("DELETE FROM insignias_alumno WHERE alumno_id = %s", (al_id,))
                cur.execute("DELETE FROM alumnos WHERE id = %s", (al_id,))
            if aula_id:
                cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
            if did:
                cur.execute("DELETE FROM docentes WHERE id = %s", (did,))
            if uid:
                cur.execute("DELETE FROM usuarios WHERE id = %s", (uid,))
            conn.commit()
