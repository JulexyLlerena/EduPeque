from typing import Any

from app.core.database import get_connection, transaction


async def list_docentes() -> list[dict[str, Any]]:
    sql = """
        SELECT d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
               d.activo AS docente_activo,
               u.correo, u.nombres, u.apellidos, u.activo AS usuario_activo, u.ultimo_acceso,
               COUNT(DISTINCT CASE WHEN ad.activo = TRUE THEN ad.aula_id END) AS total_aulas
        FROM docentes d
        INNER JOIN usuarios u ON u.id = d.usuario_id
        LEFT JOIN asignaciones_docente ad ON ad.docente_id = d.id
        GROUP BY d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
                 d.activo, u.correo, u.nombres, u.apellidos, u.activo, u.ultimo_acceso
        ORDER BY d.es_administrador DESC, u.apellidos ASC, u.nombres ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def find_docente_by_id(docente_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
               d.activo AS docente_activo,
               u.correo, u.nombres, u.apellidos, u.activo AS usuario_activo
        FROM docentes d
        INNER JOIN usuarios u ON u.id = d.usuario_id
        WHERE d.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (docente_id,))
        return await cur.fetchone()


async def has_any_admin() -> bool:
    sql = """
        SELECT d.id
        FROM docentes d
        INNER JOIN usuarios u ON u.id = d.usuario_id
        WHERE d.es_administrador = TRUE AND d.activo = TRUE AND u.activo = TRUE
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return (await cur.fetchone()) is not None


async def create_docente(
    correo: str,
    password_hash: str,
    nombres: str,
    apellidos: str,
    especialidad: str | None,
    telefono_contacto: str | None,
    es_administrador: bool = False,
) -> int:
    async with transaction() as conn:
        role_cur = await conn.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE' LIMIT 1")
        role_row = await role_cur.fetchone()
        if not role_row:
            raise RuntimeError("El rol DOCENTE no existe en el catálogo.")

        user_cur = await conn.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
            VALUES (%s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (role_row["id"], correo, password_hash, nombres, apellidos),
        )
        usuario_id = (await user_cur.fetchone())["id"]

        doc_cur = await conn.execute(
            """
            INSERT INTO docentes (usuario_id, es_administrador, especialidad, telefono_contacto, activo)
            VALUES (%s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (usuario_id, bool(es_administrador), especialidad or None, telefono_contacto or None),
        )
        return int((await doc_cur.fetchone())["id"])


async def update_docente(
    docente_id: int,
    nombres: str,
    apellidos: str,
    especialidad: str | None,
    telefono_contacto: str | None,
) -> bool:
    async with transaction() as conn:
        cur = await conn.execute(
            "SELECT usuario_id FROM docentes WHERE id = %s LIMIT 1", (docente_id,)
        )
        row = await cur.fetchone()
        if not row:
            return False

        await conn.execute(
            "UPDATE usuarios SET nombres = %s, apellidos = %s WHERE id = %s",
            (nombres, apellidos, row["usuario_id"]),
        )
        await conn.execute(
            "UPDATE docentes SET especialidad = %s, telefono_contacto = %s WHERE id = %s",
            (especialidad or None, telefono_contacto or None, docente_id),
        )
        return True


async def set_docente_status(docente_id: int, activo: bool) -> bool:
    async with transaction() as conn:
        cur = await conn.execute(
            "SELECT usuario_id FROM docentes WHERE id = %s LIMIT 1", (docente_id,)
        )
        row = await cur.fetchone()
        if not row:
            return False

        await conn.execute(
            "UPDATE docentes SET activo = %s WHERE id = %s", (bool(activo), docente_id)
        )
        await conn.execute(
            "UPDATE usuarios SET activo = %s WHERE id = %s", (bool(activo), row["usuario_id"])
        )
        return True


async def list_aulas_for_admin() -> list[dict[str, Any]]:
    sql = """
        SELECT a.id, a.nombre, a.nivel, a.periodo_lectivo, a.capacidad, a.activa,
               COUNT(DISTINCT CASE WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN m.alumno_id END)
                 AS total_alumnos,
               STRING_AGG(
                 DISTINCT CASE WHEN ad.activo = TRUE
                   THEN CONCAT(u.nombres, ' ', u.apellidos)
                 END,
                 ', '
                 ORDER BY CASE WHEN ad.activo = TRUE
                   THEN CONCAT(u.nombres, ' ', u.apellidos)
                 END ASC
               ) AS docentes_asignados
        FROM aulas a
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        LEFT JOIN asignaciones_docente ad ON ad.aula_id = a.id
        LEFT JOIN docentes d ON d.id = ad.docente_id AND d.activo = TRUE
        LEFT JOIN usuarios u ON u.id = d.usuario_id
        GROUP BY a.id, a.nombre, a.nivel, a.periodo_lectivo, a.capacidad, a.activa
        ORDER BY a.activa DESC, a.periodo_lectivo DESC, a.nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def find_aula_by_id(aula_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT id, nombre, nivel, periodo_lectivo, capacidad, activa
        FROM aulas
        WHERE id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (aula_id,))
        return await cur.fetchone()


async def count_active_alumnos_in_aula(aula_id: int, exclude_alumno_id: int | None = None) -> int:
    params: list[Any] = [aula_id]
    exclude_sql = ""
    if exclude_alumno_id:
        params.append(exclude_alumno_id)
        exclude_sql = " AND m.alumno_id <> %s"
    sql = f"""
        SELECT COUNT(DISTINCT m.alumno_id) AS total
        FROM matriculas m
        INNER JOIN alumnos al ON al.id = m.alumno_id
        WHERE m.aula_id = %s AND m.estado = 'ACTIVA' AND al.activo = TRUE{exclude_sql}
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, tuple(params))
        row = await cur.fetchone() or {}
        return int(row.get("total") or 0)


async def create_aula(nombre: str, nivel: str, periodo_lectivo: str, capacidad: int | None) -> int:
    sql = """
        INSERT INTO aulas (nombre, nivel, periodo_lectivo, capacidad, activa)
        VALUES (%s, %s, %s, %s, TRUE)
        RETURNING id
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (nombre, nivel, periodo_lectivo, capacidad))
        return int((await cur.fetchone())["id"])


async def update_aula(
    aula_id: int, nombre: str, nivel: str, periodo_lectivo: str, capacidad: int | None
) -> bool:
    sql = """
        UPDATE aulas
        SET nombre = %s, nivel = %s, periodo_lectivo = %s, capacidad = %s
        WHERE id = %s
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (nombre, nivel, periodo_lectivo, capacidad, aula_id))
        return cur.rowcount > 0


async def set_aula_status(aula_id: int, activa: bool) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE aulas SET activa = %s WHERE id = %s", (bool(activa), aula_id)
        )
        return cur.rowcount > 0


async def list_asignaciones() -> list[dict[str, Any]]:
    sql = """
        SELECT ad.id, ad.docente_id, ad.aula_id, ad.es_titular, ad.fecha_asignacion, ad.activo,
               CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre,
               u.correo AS docente_correo,
               a.nombre AS aula_nombre, a.nivel AS aula_nivel, a.periodo_lectivo
        FROM asignaciones_docente ad
        INNER JOIN docentes d ON d.id = ad.docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
        INNER JOIN aulas a ON a.id = ad.aula_id
        ORDER BY ad.activo DESC, a.nombre ASC, u.apellidos ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def assign_docente_to_aula(docente_id: int, aula_id: int, es_titular: bool = True) -> None:
    sql = """
        INSERT INTO asignaciones_docente (docente_id, aula_id, es_titular, fecha_asignacion, activo)
        VALUES (%s, %s, %s, CURRENT_DATE, TRUE)
        ON CONFLICT (docente_id, aula_id) DO UPDATE SET
            es_titular = EXCLUDED.es_titular,
            fecha_asignacion = CURRENT_DATE,
            activo = TRUE
    """
    async with get_connection() as conn:
        await conn.execute(sql, (docente_id, aula_id, bool(es_titular)))


async def set_asignacion_status(asignacion_id: int, activo: bool) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE asignaciones_docente SET activo = %s WHERE id = %s",
            (bool(activo), asignacion_id),
        )
        return cur.rowcount > 0


async def list_alumnos_for_admin() -> list[dict[str, Any]]:
    sql = """
        SELECT al.id, al.nombres, al.apellidos, al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo, al.activo,
               m.id AS matricula_id, m.aula_id, m.fecha_matricula, m.estado AS matricula_estado,
               au.nombre AS aula_nombre, au.nivel AS aula_nivel, au.activa AS aula_activa
        FROM alumnos al
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id
        ORDER BY al.activo DESC, al.apellidos ASC, al.nombres ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def create_alumno_with_optional_matricula(
    nombres: str,
    apellidos: str,
    fecha_nacimiento: str,
    avatar_codigo: str = "menta",
    aula_id: int | None = None,
) -> int:
    async with transaction() as conn:
        cur = await conn.execute(
            """
            INSERT INTO alumnos (nombres, apellidos, fecha_nacimiento, avatar_codigo, activo)
            VALUES (%s, %s, %s::DATE, %s, TRUE)
            RETURNING id
            """,
            (nombres, apellidos, fecha_nacimiento, avatar_codigo),
        )
        alumno_id = int((await cur.fetchone())["id"])

        if aula_id is not None:
            await conn.execute(
                "CALL sp_matricular_alumno_seguro(%s::BIGINT, %s::BIGINT, NULL::BIGINT)",
                (alumno_id, aula_id),
            )
        return alumno_id


async def update_alumno(
    alumno_id: int, nombres: str, apellidos: str, fecha_nacimiento: str, avatar_codigo: str
) -> bool:
    sql = """
        UPDATE alumnos
        SET nombres = %s, apellidos = %s, fecha_nacimiento = %s::DATE, avatar_codigo = %s
        WHERE id = %s
    """
    async with get_connection() as conn:
        cur = await conn.execute(
            sql, (nombres, apellidos, fecha_nacimiento, avatar_codigo or "menta", alumno_id)
        )
        return cur.rowcount > 0


async def set_alumno_status(alumno_id: int, activo: bool) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE alumnos SET activo = %s WHERE id = %s", (bool(activo), alumno_id)
        )
        return cur.rowcount > 0


async def matricular_alumno_seguro(alumno_id: int, aula_id: int) -> int:
    async with transaction() as conn:
        cur = await conn.execute(
            "CALL sp_matricular_alumno_seguro(%s::BIGINT, %s::BIGINT, NULL::BIGINT)",
            (alumno_id, aula_id),
        )
        row = await cur.fetchone()
        return int(row["out_matricula_id"])


async def close_active_matricula(alumno_id: int) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE matriculas SET estado = 'FINALIZADA' WHERE alumno_id = %s AND estado = 'ACTIVA'",
            (alumno_id,),
        )
        return cur.rowcount > 0


async def list_personal_dece() -> list[dict[str, Any]]:
    sql = """
        SELECT pd.id, pd.usuario_id, pd.cargo, pd.activo AS dece_activo,
               u.correo, u.nombres, u.apellidos, u.activo AS usuario_activo, u.ultimo_acceso
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        ORDER BY u.apellidos ASC, u.nombres ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def find_personal_dece_by_id(personal_dece_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT pd.id, pd.usuario_id, pd.cargo, pd.activo AS dece_activo,
               u.correo, u.nombres, u.apellidos, u.activo AS usuario_activo
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE pd.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (personal_dece_id,))
        return await cur.fetchone()


async def create_personal_dece(
    correo: str, password_hash: str, nombres: str, apellidos: str, cargo: str
) -> int:
    async with transaction() as conn:
        role_cur = await conn.execute("SELECT id FROM roles WHERE codigo = 'DECE' LIMIT 1")
        role_row = await role_cur.fetchone()
        if not role_row:
            raise RuntimeError("El rol DECE no existe en el catálogo.")

        user_cur = await conn.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
            VALUES (%s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (role_row["id"], correo, password_hash, nombres, apellidos),
        )
        usuario_id = (await user_cur.fetchone())["id"]

        dece_cur = await conn.execute(
            """
            INSERT INTO personal_dece (usuario_id, cargo, activo)
            VALUES (%s, %s, TRUE)
            RETURNING id
            """,
            (usuario_id, cargo or "Orientación y Bienestar"),
        )
        return int((await dece_cur.fetchone())["id"])


async def set_personal_dece_status(personal_dece_id: int, activo: bool) -> bool:
    async with transaction() as conn:
        cur = await conn.execute(
            "SELECT usuario_id FROM personal_dece WHERE id = %s LIMIT 1",
            (personal_dece_id,),
        )
        row = await cur.fetchone()
        if not row:
            return False

        await conn.execute(
            "UPDATE personal_dece SET activo = %s WHERE id = %s",
            (bool(activo), personal_dece_id),
        )
        await conn.execute(
            "UPDATE usuarios SET activo = %s WHERE id = %s",
            (bool(activo), row["usuario_id"]),
        )
        return True

