from typing import Any

from app.core.database import get_connection, transaction


def _build_like_param(search: str) -> str:
    return f"%{search.strip()}%"


async def list_docentes(
    search: str = "",
    rol: str = "",
    activo: bool | None = None,
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        like = _build_like_param(search)
        params.extend([like, like, like, like, like])
        where_clauses.append(
            "(CONCAT(u.nombres, ' ', u.apellidos) ILIKE %s "
            "OR COALESCE(u.cedula, '') ILIKE %s "
            "OR u.correo ILIKE %s "
            "OR COALESCE(d.especialidad, '') ILIKE %s "
            "OR COALESCE(d.telefono_contacto, '') ILIKE %s)"
        )
    if rol == "admin":
        where_clauses.append("d.es_administrador = TRUE")
    elif rol == "docente":
        where_clauses.append("d.es_administrador = FALSE")
    if activo is not None:
        params.append(activo)
        where_clauses.append("(d.activo AND u.activo) = %s")

    where_sql = " AND ".join(where_clauses)
    count_sql = f"""
        SELECT COUNT(*) AS total
        FROM docentes d
        INNER JOIN usuarios u ON u.id = d.usuario_id
        WHERE {where_sql}
    """
    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
               d.activo AS docente_activo,
               u.correo, u.nombres, u.apellidos, u.cedula, u.activo AS usuario_activo, u.ultimo_acceso,
               COUNT(DISTINCT CASE WHEN ad.activo = TRUE THEN ad.aula_id END) AS total_aulas
        FROM docentes d
        INNER JOIN usuarios u ON u.id = d.usuario_id
        LEFT JOIN asignaciones_docente ad ON ad.docente_id = d.id
        WHERE {where_sql}
        GROUP BY d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
                 d.activo, u.correo, u.nombres, u.apellidos, u.cedula, u.activo, u.ultimo_acceso
        ORDER BY d.es_administrador DESC, u.apellidos ASC, u.nombres ASC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


async def find_docente_by_id(docente_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT d.id, d.usuario_id, d.es_administrador, d.especialidad, d.telefono_contacto,
               d.activo AS docente_activo,
               u.correo, u.nombres, u.apellidos, u.cedula, u.activo AS usuario_activo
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
    cedula: str | None = None,
) -> int:
    async with transaction() as conn:
        role_cur = await conn.execute("SELECT id FROM roles WHERE codigo = 'DOCENTE' LIMIT 1")
        role_row = await role_cur.fetchone()
        if not role_row:
            raise RuntimeError("El rol DOCENTE no existe en el catálogo.")

        user_cur = await conn.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, cedula, activo)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (role_row["id"], correo, password_hash, nombres, apellidos, cedula or None),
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
    cedula: str | None = None,
) -> bool:
    async with transaction() as conn:
        cur = await conn.execute(
            "SELECT usuario_id FROM docentes WHERE id = %s LIMIT 1", (docente_id,)
        )
        row = await cur.fetchone()
        if not row:
            return False

        await conn.execute(
            """
            UPDATE usuarios
            SET nombres = %s,
                apellidos = %s,
                cedula = COALESCE(%s, cedula)
            WHERE id = %s
            """,
            (nombres, apellidos, cedula or None, row["usuario_id"]),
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


async def list_aulas_for_admin(
    search: str = "",
    nivel: str = "",
    curso: str = "",
    paralelo: str = "",
    periodo_lectivo: str = "",
    activa: bool | None = None,
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        like = _build_like_param(search)
        params.extend([like, like, like, like, like, like])
        where_clauses.append(
            "(a.nombre ILIKE %s "
            "OR a.nivel ILIKE %s "
            "OR COALESCE(a.curso, '') ILIKE %s "
            "OR COALESCE(a.paralelo, '') ILIKE %s "
            "OR a.periodo_lectivo ILIKE %s "
            "OR EXISTS ("
            "  SELECT 1 FROM asignaciones_docente ad2 "
            "  INNER JOIN docentes d2 ON d2.id = ad2.docente_id AND d2.activo = TRUE "
            "  INNER JOIN usuarios u2 ON u2.id = d2.usuario_id "
            "  WHERE ad2.aula_id = a.id AND ad2.activo = TRUE "
            "    AND CONCAT(u2.nombres, ' ', u2.apellidos) ILIKE %s"
            "))"
        )
    if nivel.strip():
        params.append(nivel.strip())
        where_clauses.append("LOWER(TRIM(a.nivel)) = LOWER(%s)")
    if curso.strip():
        params.append(curso.strip())
        where_clauses.append("LOWER(TRIM(COALESCE(a.curso, ''))) = LOWER(%s)")
    if paralelo.strip():
        params.append(paralelo.strip())
        where_clauses.append("UPPER(TRIM(COALESCE(a.paralelo, ''))) = UPPER(%s)")
    if periodo_lectivo.strip():
        params.append(periodo_lectivo.strip())
        where_clauses.append("LOWER(TRIM(a.periodo_lectivo)) = LOWER(%s)")
    if activa is not None:
        params.append(activa)
        where_clauses.append("a.activa = %s")

    where_sql = " AND ".join(where_clauses)
    count_sql = f"SELECT COUNT(*) AS total FROM aulas a WHERE {where_sql}"
    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa,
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
               ) AS docentes_asignados,
               (
                 SELECT CONCAT(ut.nombres, ' ', ut.apellidos)
                 FROM asignaciones_docente adt
                 INNER JOIN docentes dt ON dt.id = adt.docente_id AND dt.activo = TRUE
                 INNER JOIN usuarios ut ON ut.id = dt.usuario_id
                 WHERE adt.aula_id = a.id AND adt.activo = TRUE
                 ORDER BY adt.es_titular DESC, adt.id ASC
                 LIMIT 1
               ) AS docente_titular
        FROM aulas a
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        LEFT JOIN asignaciones_docente ad ON ad.aula_id = a.id
        LEFT JOIN docentes d ON d.id = ad.docente_id AND d.activo = TRUE
        LEFT JOIN usuarios u ON u.id = d.usuario_id
        WHERE {where_sql}
        GROUP BY a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa
        ORDER BY a.activa DESC, a.periodo_lectivo DESC, a.nivel ASC,
                 a.curso ASC NULLS LAST, a.paralelo ASC NULLS LAST, a.nombre ASC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


async def find_aula_by_id(aula_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT id, nombre, nivel, curso, paralelo, periodo_lectivo, capacidad, activa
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


async def create_aula(
    nombre: str,
    nivel: str,
    periodo_lectivo: str,
    capacidad: int | None,
    curso: str | None = None,
    paralelo: str | None = None,
) -> int:
    sql = """
        INSERT INTO aulas (nombre, nivel, curso, paralelo, periodo_lectivo, capacidad, activa)
        VALUES (%s, %s, %s, %s, %s, %s, TRUE)
        RETURNING id
    """
    async with get_connection() as conn:
        cur = await conn.execute(
            sql, (nombre, nivel, curso or None, paralelo or None, periodo_lectivo, capacidad)
        )
        return int((await cur.fetchone())["id"])


async def update_aula(
    aula_id: int,
    nombre: str,
    nivel: str,
    periodo_lectivo: str,
    capacidad: int | None,
    curso: str | None = None,
    paralelo: str | None = None,
) -> bool:
    sql = """
        UPDATE aulas
        SET nombre = %s,
            nivel = %s,
            curso = %s,
            paralelo = %s,
            periodo_lectivo = %s,
            capacidad = %s
        WHERE id = %s
    """
    async with get_connection() as conn:
        cur = await conn.execute(
            sql,
            (nombre, nivel, curso or None, paralelo or None, periodo_lectivo, capacidad, aula_id),
        )
        return cur.rowcount > 0


async def set_aula_status(aula_id: int, activa: bool) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE aulas SET activa = %s WHERE id = %s", (bool(activa), aula_id)
        )
        return cur.rowcount > 0


async def list_asignaciones(
    search: str = "",
    aula_id: int | None = None,
    docente_id: int | None = None,
    activo: bool | None = None,
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        like = _build_like_param(search)
        params.extend([like, like, like, like, like, like])
        where_clauses.append(
            "(CONCAT(u.nombres, ' ', u.apellidos) ILIKE %s "
            "OR COALESCE(u.cedula, '') ILIKE %s "
            "OR u.correo ILIKE %s "
            "OR a.nombre ILIKE %s "
            "OR COALESCE(a.curso, '') ILIKE %s "
            "OR COALESCE(a.paralelo, '') ILIKE %s)"
        )
    if aula_id is not None:
        params.append(aula_id)
        where_clauses.append("ad.aula_id = %s")
    if docente_id is not None:
        params.append(docente_id)
        where_clauses.append("ad.docente_id = %s")
    if activo is not None:
        params.append(activo)
        where_clauses.append("ad.activo = %s")

    where_sql = " AND ".join(where_clauses)
    count_sql = f"""
        SELECT COUNT(*) AS total
        FROM asignaciones_docente ad
        INNER JOIN docentes d ON d.id = ad.docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
        INNER JOIN aulas a ON a.id = ad.aula_id
        WHERE {where_sql}
    """
    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT ad.id, ad.docente_id, ad.aula_id, ad.es_titular, ad.fecha_asignacion, ad.activo,
               CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre,
               u.cedula AS docente_cedula,
               u.correo AS docente_correo,
               a.nombre AS aula_nombre, a.nivel AS aula_nivel,
               a.curso AS aula_curso, a.paralelo AS aula_paralelo,
               a.periodo_lectivo
        FROM asignaciones_docente ad
        INNER JOIN docentes d ON d.id = ad.docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
        INNER JOIN aulas a ON a.id = ad.aula_id
        WHERE {where_sql}
        ORDER BY ad.activo DESC, a.curso ASC NULLS LAST, a.paralelo ASC NULLS LAST,
                 a.nombre ASC, u.apellidos ASC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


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


async def list_alumnos_for_admin(
    search: str = "",
    aula_id: int | None = None,
    nivel: str = "",
    curso: str = "",
    paralelo: str = "",
    activo: bool | None = None,
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        like = _build_like_param(search)
        params.extend([like, like, like, like, like, like, like])
        where_clauses.append(
            "(CONCAT(al.nombres, ' ', al.apellidos) ILIKE %s "
            "OR al.nombres ILIKE %s "
            "OR al.apellidos ILIKE %s "
            "OR COALESCE(al.cedula, '') ILIKE %s "
            "OR COALESCE(au.nombre, '') ILIKE %s "
            "OR COALESCE(au.curso, '') ILIKE %s "
            "OR COALESCE(au.paralelo, '') ILIKE %s)"
        )
    if aula_id is not None:
        params.append(aula_id)
        where_clauses.append("au.id = %s")
    if nivel.strip():
        params.append(nivel.strip())
        where_clauses.append("LOWER(TRIM(COALESCE(au.nivel, ''))) = LOWER(%s)")
    if curso.strip():
        params.append(curso.strip())
        where_clauses.append("LOWER(TRIM(COALESCE(au.curso, ''))) = LOWER(%s)")
    if paralelo.strip():
        params.append(paralelo.strip())
        where_clauses.append("UPPER(TRIM(COALESCE(au.paralelo, ''))) = UPPER(%s)")
    if activo is not None:
        params.append(activo)
        where_clauses.append("al.activo = %s")

    where_sql = " AND ".join(where_clauses)
    base_from = """
        FROM alumnos al
        LEFT JOIN LATERAL (
          SELECT m2.id, m2.aula_id, m2.fecha_matricula, m2.estado
          FROM matriculas m2
          WHERE m2.alumno_id = al.id
          ORDER BY CASE m2.estado WHEN 'ACTIVA' THEN 1 WHEN 'FINALIZADA' THEN 2 ELSE 3 END,
                   m2.fecha_matricula DESC, m2.id DESC
          LIMIT 1
        ) m ON TRUE
        LEFT JOIN aulas au ON au.id = m.aula_id
    """
    count_sql = f"SELECT COUNT(*) AS total {base_from} WHERE {where_sql}"

    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
               al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo, al.activo,
               m.id AS matricula_id, m.aula_id, m.fecha_matricula, m.estado AS matricula_estado,
               au.nombre AS aula_nombre, au.nivel AS aula_nivel,
               au.curso AS aula_curso, au.paralelo AS aula_paralelo,
               au.periodo_lectivo, au.activa AS aula_activa
        {base_from}
        WHERE {where_sql}
        ORDER BY al.activo DESC, al.apellidos ASC, al.nombres ASC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


async def list_aulas_catalog_filters() -> dict[str, list[str]]:
    sql = """
        SELECT
          ARRAY(
            SELECT DISTINCT TRIM(nivel)
            FROM aulas WHERE TRIM(COALESCE(nivel, '')) <> '' ORDER BY 1
          ) AS niveles,
          ARRAY(
            SELECT DISTINCT TRIM(curso)
            FROM aulas WHERE TRIM(COALESCE(curso, '')) <> '' ORDER BY 1
          ) AS cursos,
          ARRAY(
            SELECT DISTINCT UPPER(TRIM(paralelo))
            FROM aulas WHERE TRIM(COALESCE(paralelo, '')) <> '' ORDER BY 1
          ) AS paralelos,
          ARRAY(
            SELECT DISTINCT TRIM(periodo_lectivo)
            FROM aulas WHERE TRIM(COALESCE(periodo_lectivo, '')) <> '' ORDER BY 1 DESC
          ) AS periodos
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        row = await cur.fetchone() or {}
    return {
        "niveles": list(row.get("niveles") or []),
        "cursos": list(row.get("cursos") or []),
        "paralelos": list(row.get("paralelos") or []),
        "periodos": list(row.get("periodos") or []),
    }


async def create_alumno_with_optional_matricula(
    nombres: str,
    apellidos: str,
    fecha_nacimiento: str,
    avatar_codigo: str = "menta",
    aula_id: int | None = None,
    cedula: str | None = None,
    genero: str | None = None,
    ciudad: str | None = None,
) -> int:
    async with transaction() as conn:
        cur = await conn.execute(
            """
            INSERT INTO alumnos
              (nombres, apellidos, cedula, genero, ciudad, fecha_nacimiento, avatar_codigo, activo)
            VALUES (%s, %s, %s, %s, %s, %s::DATE, %s, TRUE)
            RETURNING id
            """,
            (
                nombres,
                apellidos,
                cedula or None,
                genero or None,
                ciudad or None,
                fecha_nacimiento,
                avatar_codigo,
            ),
        )
        alumno_id = int((await cur.fetchone())["id"])

        if aula_id is not None:
            await conn.execute(
                "CALL sp_matricular_alumno_seguro(%s::BIGINT, %s::BIGINT, NULL::BIGINT)",
                (alumno_id, aula_id),
            )
        return alumno_id


async def update_alumno(
    alumno_id: int,
    nombres: str,
    apellidos: str,
    fecha_nacimiento: str,
    avatar_codigo: str,
    cedula: str | None = None,
    genero: str | None = None,
    ciudad: str | None = None,
) -> bool:
    sql = """
        UPDATE alumnos
        SET nombres = %s,
            apellidos = %s,
            cedula = COALESCE(%s, cedula),
            genero = COALESCE(%s, genero),
            ciudad = COALESCE(%s, ciudad),
            fecha_nacimiento = %s::DATE,
            avatar_codigo = %s
        WHERE id = %s
    """
    async with get_connection() as conn:
        cur = await conn.execute(
            sql,
            (
                nombres,
                apellidos,
                cedula or None,
                genero or None,
                ciudad or None,
                fecha_nacimiento,
                avatar_codigo or "menta",
                alumno_id,
            ),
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


async def list_personal_dece(
    search: str = "",
    activo: bool | None = None,
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if search.strip():
        like = _build_like_param(search)
        params.extend([like, like, like, like, like])
        where_clauses.append(
            "(CONCAT(u.nombres, ' ', u.apellidos) ILIKE %s "
            "OR COALESCE(u.cedula, '') ILIKE %s "
            "OR u.correo ILIKE %s "
            "OR pd.cargo ILIKE %s "
            "OR COALESCE(pd.telefono_contacto, '') ILIKE %s)"
        )
    if activo is not None:
        params.append(activo)
        where_clauses.append("(pd.activo AND u.activo) = %s")

    where_sql = " AND ".join(where_clauses)
    count_sql = f"""
        SELECT COUNT(*) AS total
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE {where_sql}
    """
    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT pd.id, pd.usuario_id, pd.cargo, pd.telefono_contacto, pd.activo AS dece_activo,
               u.correo, u.nombres, u.apellidos, u.cedula, u.activo AS usuario_activo, u.ultimo_acceso
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE {where_sql}
        ORDER BY u.apellidos ASC, u.nombres ASC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


async def find_personal_dece_by_id(personal_dece_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT pd.id, pd.usuario_id, pd.cargo, pd.telefono_contacto, pd.activo AS dece_activo,
               u.correo, u.nombres, u.apellidos, u.cedula, u.activo AS usuario_activo
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE pd.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (personal_dece_id,))
        return await cur.fetchone()


async def create_personal_dece(
    correo: str,
    password_hash: str,
    nombres: str,
    apellidos: str,
    cargo: str,
    cedula: str | None = None,
    telefono_contacto: str | None = None,
) -> int:
    async with transaction() as conn:
        role_cur = await conn.execute("SELECT id FROM roles WHERE codigo = 'DECE' LIMIT 1")
        role_row = await role_cur.fetchone()
        if not role_row:
            raise RuntimeError("El rol DECE no existe en el catálogo.")

        user_cur = await conn.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, cedula, activo)
            VALUES (%s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (role_row["id"], correo, password_hash, nombres, apellidos, cedula or None),
        )
        usuario_id = (await user_cur.fetchone())["id"]

        dece_cur = await conn.execute(
            """
            INSERT INTO personal_dece (usuario_id, cargo, telefono_contacto, activo)
            VALUES (%s, %s, %s, TRUE)
            RETURNING id
            """,
            (usuario_id, cargo or "Orientación y Bienestar", telefono_contacto or None),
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
