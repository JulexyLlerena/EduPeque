from typing import Any

from app.core.database import get_connection


async def get_kpis() -> dict[str, int]:
    sql = """
        SELECT
          COUNT(CASE WHEN sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO') THEN 1 END)
            AS casos_activos,
          COUNT(CASE WHEN sd.estado = 'PENDIENTE_REVISION' THEN 1 END) AS pendiente_revision,
          COUNT(CASE WHEN sd.estado = 'EN_ACOMPANAMIENTO' THEN 1 END) AS en_acompanamiento
        FROM seguimientos_dece sd
        INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        row = await cur.fetchone() or {}
    return {
        "casosActivos": int(row.get("casos_activos") or 0),
        "pendienteRevision": int(row.get("pendiente_revision") or 0),
        "enAcompanamiento": int(row.get("en_acompanamiento") or 0),
    }


async def list_aulas_activas() -> list[dict[str, Any]]:
    sql = """
        SELECT id, nombre, nivel, curso, paralelo, periodo_lectivo
        FROM aulas
        WHERE activa = TRUE
        ORDER BY nivel ASC, curso ASC NULLS LAST, paralelo ASC NULLS LAST, nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def list_casos(
    aula_id: int | None = None,
    estado: str | None = None,
    search: str = "",
    curso: str = "",
    paralelo: str = "",
    page: int | None = None,
    page_size: int = 10,
) -> dict[str, Any]:
    where_clauses = ["al.activo = TRUE"]
    params: list[Any] = []

    if aula_id:
        params.append(aula_id)
        where_clauses.append("au.id = %s")
    if estado:
        params.append(estado)
        where_clauses.append("sd.estado = %s")
    if curso.strip():
        params.append(curso.strip())
        where_clauses.append("LOWER(TRIM(COALESCE(au.curso, ''))) = LOWER(%s)")
    if paralelo.strip():
        params.append(paralelo.strip())
        where_clauses.append("UPPER(TRIM(COALESCE(au.paralelo, ''))) = UPPER(%s)")
    if search.strip():
        like = f"%{search.strip()}%"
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

    where_sql = " AND ".join(where_clauses)
    base_from = """
        FROM seguimientos_dece sd
        INNER JOIN alumnos al ON al.id = sd.alumno_id
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
        LEFT JOIN categorias_conducta cc ON cc.id = rc.categoria_id
    """
    count_sql = f"SELECT COUNT(*) AS total {base_from} WHERE {where_sql}"

    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT sd.id, sd.alumno_id, sd.ultimo_registro_id, sd.estado,
               sd.fecha_apertura, sd.fecha_actualizacion,
               al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
               al.cedula AS alumno_cedula, al.avatar_codigo,
               au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
               au.curso AS aula_curso, au.paralelo AS aula_paralelo,
               rc.fecha_registro AS ultimo_registro_fecha,
               rc.puntaje AS ultimo_registro_puntaje,
               cc.nombre AS ultima_categoria,
               (SELECT COUNT(*)
                FROM registros_conducta rc2
                WHERE rc2.alumno_id = sd.alumno_id AND rc2.requiere_seguimiento_dece = TRUE)
                 AS total_registros_marcados
        {base_from}
        WHERE {where_sql}
        ORDER BY CASE sd.estado
                   WHEN 'PENDIENTE_REVISION' THEN 1
                   WHEN 'EN_ACOMPANAMIENTO' THEN 2
                   WHEN 'CERRADO' THEN 3
                   ELSE 4
                 END,
                 sd.fecha_actualizacion DESC, sd.id DESC
        {limit_sql}
    """
    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


async def find_caso_by_id(seguimiento_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT sd.id, sd.alumno_id, sd.ultimo_registro_id, sd.estado,
               sd.fecha_apertura, sd.fecha_actualizacion,
               al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
               al.cedula AS alumno_cedula,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS alumno_edad,
               al.avatar_codigo,
               au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
               au.curso AS aula_curso, au.paralelo AS aula_paralelo,
               rc.puntaje AS ultimo_puntaje, rc.observacion AS ultima_observacion,
               rc.fecha_registro AS ultima_fecha_registro,
               cc.nombre AS ultima_categoria,
               CONCAT(udoc.nombres, ' ', udoc.apellidos) AS docente_nombre
        FROM seguimientos_dece sd
        INNER JOIN alumnos al ON al.id = sd.alumno_id
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
        LEFT JOIN categorias_conducta cc ON cc.id = rc.categoria_id
        LEFT JOIN docentes doc ON doc.id = rc.docente_id
        LEFT JOIN usuarios udoc ON udoc.id = doc.usuario_id
        WHERE sd.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (seguimiento_id,))
        return await cur.fetchone()


async def list_observaciones_by_seguimiento(seguimiento_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT od.id, od.seguimiento_id, od.nota_interna, od.proximo_paso, od.fecha_observacion,
               pd.cargo,
               CONCAT(u.nombres, ' ', u.apellidos) AS autor_nombre
        FROM observaciones_dece od
        INNER JOIN personal_dece pd ON pd.id = od.personal_dece_id
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE od.seguimiento_id = %s
        ORDER BY od.fecha_observacion DESC, od.id DESC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (seguimiento_id,))
        return await cur.fetchall()


async def find_personal_dece_by_usuario_id(usuario_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT id, cargo, activo
        FROM personal_dece
        WHERE usuario_id = %s AND activo = TRUE
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (usuario_id,))
        return await cur.fetchone()


async def update_estado_caso(seguimiento_id: int, nuevo_estado: str) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "UPDATE seguimientos_dece SET estado = %s WHERE id = %s",
            (nuevo_estado, seguimiento_id),
        )
        return cur.rowcount > 0


async def create_observacion(
    seguimiento_id: int,
    personal_dece_id: int,
    nota_interna: str,
    proximo_paso: str | None = None,
) -> int:
    sql = """
        INSERT INTO observaciones_dece (seguimiento_id, personal_dece_id, nota_interna, proximo_paso)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """
    async with get_connection() as conn:
        cur = await conn.execute(
            sql, (seguimiento_id, personal_dece_id, nota_interna, proximo_paso or None)
        )
        return int((await cur.fetchone())["id"])


async def get_consolidado_por_aula(periodo_lectivo: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM fn_consolidado_dece_por_aula(%s)"
    async with get_connection() as conn:
        cur = await conn.execute(sql, (periodo_lectivo,))
        rows = await cur.fetchall()
    for row in rows:
        if row.get("promedio_puntaje") is not None:
            row["promedio_puntaje"] = float(row["promedio_puntaje"])
    return rows
