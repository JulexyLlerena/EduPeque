from datetime import datetime
from typing import Any

from app.core.database import get_connection, transaction


async def find_aulas_assigned_to_docente(docente_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT a.id, a.nombre, a.nivel, a.periodo_lectivo, a.capacidad, a.activa,
               ad.es_titular, ad.fecha_asignacion,
               COUNT(DISTINCT CASE WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN m.alumno_id END)
                 AS total_alumnos
        FROM asignaciones_docente ad
        INNER JOIN aulas a ON a.id = ad.aula_id
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        WHERE ad.docente_id = %s AND ad.activo = TRUE AND a.activa = TRUE
        GROUP BY a.id, a.nombre, a.nivel, a.periodo_lectivo, a.capacidad, a.activa,
                 ad.es_titular, ad.fecha_asignacion
        ORDER BY a.nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (docente_id,))
        return await cur.fetchall()


async def find_all_active_aulas() -> list[dict[str, Any]]:
    sql = """
        SELECT id, nombre, nivel, periodo_lectivo, capacidad, activa
        FROM aulas
        WHERE activa = TRUE
        ORDER BY periodo_lectivo DESC, nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def get_aula_kpis(aula_id: int) -> dict[str, int]:
    sql = """
        SELECT
          (SELECT COUNT(DISTINCT m.alumno_id)
           FROM matriculas m
           INNER JOIN alumnos al ON al.id = m.alumno_id
           WHERE m.aula_id = %s AND m.estado = 'ACTIVA' AND al.activo = TRUE) AS alumnos_en_aula,
          (SELECT COUNT(*)
           FROM registros_conducta rc
           WHERE rc.aula_id = %s AND rc.fecha_registro::DATE = CURRENT_DATE) AS registros_hoy,
          (SELECT COUNT(DISTINCT sd.alumno_id)
           FROM seguimientos_dece sd
           INNER JOIN matriculas m ON m.alumno_id = sd.alumno_id AND m.estado = 'ACTIVA'
           INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
           WHERE m.aula_id = %s AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO'))
             AS en_seguimiento
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (aula_id, aula_id, aula_id))
        row = await cur.fetchone() or {}
    return {
        "alumnosEnAula": int(row.get("alumnos_en_aula") or 0),
        "registrosHoy": int(row.get("registros_hoy") or 0),
        "enSeguimiento": int(row.get("en_seguimiento") or 0),
    }


async def find_alumnos_by_aula(
    aula_id: int,
    search: str = "",
    filtro: str = "todos",
    page: int = 1,
    page_size: int = 6,
) -> dict[str, Any]:
    params: list[Any] = [aula_id]
    where_clauses = ["m.aula_id = %s", "m.estado = 'ACTIVA'", "al.activo = TRUE"]

    if search:
        params.append(f"%{search}%")
        where_clauses.append("CONCAT(al.nombres, ' ', al.apellidos) ILIKE %s")

    if filtro == "seguimiento":
        where_clauses.append(
            "EXISTS (SELECT 1 FROM seguimientos_dece sd "
            "WHERE sd.alumno_id = al.id AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO'))"
        )
    elif filtro == "sin_novedades":
        where_clauses.append(
            "NOT EXISTS (SELECT 1 FROM seguimientos_dece sd "
            "WHERE sd.alumno_id = al.id AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO'))"
        )

    where_sql = " AND ".join(where_clauses)
    offset = (page - 1) * page_size

    count_sql = f"""
        SELECT COUNT(DISTINCT al.id) AS total
        FROM alumnos al
        INNER JOIN matriculas m ON m.alumno_id = al.id
        WHERE {where_sql}
    """
    items_sql = f"""
        SELECT al.id, al.nombres, al.apellidos, al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo,
               COUNT(rc.id) AS total_registros,
               EXISTS (
                 SELECT 1 FROM seguimientos_dece sd
                 WHERE sd.alumno_id = al.id AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
               ) AS requiere_seguimiento
        FROM alumnos al
        INNER JOIN matriculas m ON m.alumno_id = al.id
        LEFT JOIN registros_conducta rc ON rc.alumno_id = al.id
        WHERE {where_sql}
        GROUP BY al.id, al.nombres, al.apellidos, al.fecha_nacimiento, al.avatar_codigo
        ORDER BY al.apellidos ASC, al.nombres ASC
        LIMIT %s OFFSET %s
    """
    async with get_connection() as conn:
        count_cur = await conn.execute(count_sql, tuple(params))
        count_row = await count_cur.fetchone() or {}
        items_cur = await conn.execute(items_sql, (*params, page_size, offset))
        items = await items_cur.fetchall()

    return {"total": int(count_row.get("total") or 0), "items": items}


async def find_alumno_by_id_with_aula(alumno_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT al.id, al.nombres, al.apellidos, al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo, al.nivel_explorador, al.puntos_aventura, al.activo,
               m.id AS matricula_id, m.aula_id, m.fecha_matricula,
               au.nombre AS aula_nombre, au.nivel AS aula_nivel, au.periodo_lectivo,
               EXISTS (
                 SELECT 1 FROM seguimientos_dece sd
                 WHERE sd.alumno_id = al.id AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
               ) AS en_seguimiento
        FROM alumnos al
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        WHERE al.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (alumno_id,))
        return await cur.fetchone()


async def is_alumno_in_docente_aulas(docente_id: int, alumno_id: int) -> bool:
    sql = """
        SELECT al.id
        FROM alumnos al
        INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        INNER JOIN aulas a ON a.id = m.aula_id AND a.activa = TRUE
        INNER JOIN asignaciones_docente ad ON ad.aula_id = a.id AND ad.activo = TRUE
        WHERE al.id = %s AND al.activo = TRUE AND ad.docente_id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (alumno_id, docente_id))
        return (await cur.fetchone()) is not None


async def list_categorias_activas() -> list[dict[str, Any]]:
    sql = "SELECT id, nombre, descripcion FROM categorias_conducta WHERE activa = TRUE ORDER BY id ASC"
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def create_registro_conducta_via_sp(
    alumno_id: int,
    aula_id: int,
    docente_id: int,
    categoria_id: int,
    puntaje: int,
    observacion: str,
    requiere_seguimiento_dece: bool,
) -> int:
    sql = """
        CALL sp_registrar_conducta_y_derivacion(
            %s::BIGINT,
            %s::BIGINT,
            %s::BIGINT,
            %s::SMALLINT,
            %s::SMALLINT,
            %s::VARCHAR,
            %s::BOOLEAN,
            NULL::TIMESTAMPTZ,
            NULL::BIGINT,
            NULL::BIGINT
        )
    """
    async with transaction() as conn:
        cur = await conn.execute(
            sql,
            (
                alumno_id,
                aula_id,
                docente_id,
                categoria_id,
                puntaje,
                observacion,
                bool(requiere_seguimiento_dece),
            ),
        )
        row = await cur.fetchone()
        return int(row["out_registro_id"])


async def get_historial_alumno(
    alumno_id: int,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id: int | None = None,
    page: int = 1,
    page_size: int = 4,
) -> dict[str, Any]:
    params: list[Any] = [alumno_id]
    where_clauses = ["rc.alumno_id = %s"]

    if fecha_inicio:
        params.append(fecha_inicio)
        where_clauses.append("rc.fecha_registro::DATE >= %s::DATE")
    if fecha_fin:
        params.append(fecha_fin)
        where_clauses.append("rc.fecha_registro::DATE <= %s::DATE")
    if categoria_id:
        params.append(categoria_id)
        where_clauses.append("rc.categoria_id = %s")

    where_sql = " AND ".join(where_clauses)
    offset = (page - 1) * page_size

    kpi_sql = f"""
        SELECT
          COUNT(*) AS registros_totales,
          AVG(rc.puntaje) AS promedio_periodo,
          SUM(CASE WHEN rc.requiere_seguimiento_dece = TRUE THEN 1 ELSE 0 END)
            AS registros_con_seguimiento
        FROM registros_conducta rc
        WHERE {where_sql}
    """
    items_sql = f"""
        SELECT rc.id, rc.puntaje, rc.observacion, rc.requiere_seguimiento_dece, rc.fecha_registro,
               cc.id AS categoria_id, cc.nombre AS categoria_nombre,
               CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre
        FROM registros_conducta rc
        INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
        INNER JOIN docentes d ON d.id = rc.docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
        WHERE {where_sql}
        ORDER BY rc.fecha_registro DESC, rc.id DESC
        LIMIT %s OFFSET %s
    """

    async with get_connection() as conn:
        kpi_cur = await conn.execute(kpi_sql, tuple(params))
        stats = await kpi_cur.fetchone() or {}
        items_cur = await conn.execute(items_sql, (*params, page_size, offset))
        items = await items_cur.fetchall()

    avg_raw = stats.get("promedio_periodo")
    return {
        "kpis": {
            "registrosTotales": int(stats.get("registros_totales") or 0),
            "promedioPeriodo": round(float(avg_raw), 1) if avg_raw is not None else 0,
            "registrosConSeguimiento": int(stats.get("registros_con_seguimiento") or 0),
        },
        "items": items,
    }


async def expire_outdated_codes() -> int:
    async with get_connection() as conn:
        cur = await conn.execute("SELECT fn_expirar_codigos_vencidos() AS updated")
        row = await cur.fetchone() or {}
        return int(row.get("updated") or 0)


async def exists_by_code(codigo: str) -> bool:
    async with get_connection() as conn:
        cur = await conn.execute(
            "SELECT id FROM codigos_invitacion WHERE codigo = %s LIMIT 1", (codigo,)
        )
        return (await cur.fetchone()) is not None


async def create_invitation_code(
    codigo: str, alumno_id: int, docente_id: int, fecha_expiracion: datetime
) -> int:
    sql = """
        INSERT INTO codigos_invitacion
          (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
        VALUES (%s, %s, %s, 'ACTIVO', %s)
        RETURNING id
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (codigo, alumno_id, docente_id, fecha_expiracion))
        row = await cur.fetchone()
        return int(row["id"])


async def find_code_by_id(codigo_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT id, codigo, alumno_id, generado_por_docente_id, estado,
               fecha_expiracion, fecha_uso, created_at
        FROM codigos_invitacion
        WHERE id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (codigo_id,))
        return await cur.fetchone()


async def find_code_by_code(codigo: str) -> dict[str, Any] | None:
    async with transaction() as conn:
        await conn.execute("SELECT fn_expirar_codigos_vencidos()")
        cur = await conn.execute(
            """
            SELECT ci.id, ci.codigo, ci.alumno_id, ci.estado, ci.fecha_expiracion, ci.fecha_uso,
                   al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos
            FROM codigos_invitacion ci
            INNER JOIN alumnos al ON al.id = ci.alumno_id
            WHERE ci.codigo = %s
            LIMIT 1
            """,
            (codigo,),
        )
        return await cur.fetchone()


async def list_codes_for_docente(
    docente_id: int, es_administrador: bool = False, alumno_id: int | None = None
) -> list[dict[str, Any]]:
    where_clauses = ["1=1"]
    params: list[Any] = []

    if not es_administrador:
        params.append(docente_id)
        where_clauses.append(
            """EXISTS (
                SELECT 1
                FROM matriculas m
                INNER JOIN asignaciones_docente ad ON ad.aula_id = m.aula_id AND ad.activo = TRUE
                WHERE m.alumno_id = ci.alumno_id AND m.estado = 'ACTIVA' AND ad.docente_id = %s
            )"""
        )

    if alumno_id:
        params.append(alumno_id)
        where_clauses.append("ci.alumno_id = %s")

    sql = f"""
        SELECT ci.id, ci.codigo, ci.alumno_id, ci.estado, ci.fecha_expiracion,
               ci.fecha_uso, ci.created_at,
               CONCAT(al.nombres, ' ', al.apellidos) AS alumno_nombre,
               au.nombre AS aula_nombre,
               CONCAT(u.nombres, ' ', u.apellidos) AS generado_por
        FROM codigos_invitacion ci
        INNER JOIN alumnos al ON al.id = ci.alumno_id
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id
        INNER JOIN docentes d ON d.id = ci.generado_por_docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
        WHERE {' AND '.join(where_clauses)}
        ORDER BY ci.created_at DESC, ci.id DESC
    """
    async with transaction() as conn:
        await conn.execute("SELECT fn_expirar_codigos_vencidos()")
        cur = await conn.execute(sql, tuple(params))
        return await cur.fetchall()


async def revoke_code(codigo_id: int) -> bool:
    sql = """
        UPDATE codigos_invitacion
        SET estado = 'REVOCADO'
        WHERE id = %s AND estado = 'ACTIVO'
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (codigo_id,))
        return cur.rowcount > 0


async def get_reportes_docente(
    docente_id: int, es_administrador: bool = False, aula_id: int | None = None
) -> dict[str, Any]:
    aula_filter_clauses = ["a.activa = TRUE"]
    params: list[Any] = []
    if not es_administrador:
        params.append(docente_id)
        aula_filter_clauses.append(
            "EXISTS (SELECT 1 FROM asignaciones_docente ad "
            "WHERE ad.aula_id = a.id AND ad.docente_id = %s AND ad.activo = TRUE)"
        )
    if aula_id:
        params.append(aula_id)
        aula_filter_clauses.append("a.id = %s")

    where_sql = " AND ".join(aula_filter_clauses)

    aulas_sql = f"""
        SELECT a.id, a.nombre, a.nivel, a.periodo_lectivo,
               COUNT(DISTINCT CASE WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN al.id END)
                 AS total_alumnos,
               COUNT(DISTINCT rc.id) AS total_registros,
               ROUND(AVG(rc.puntaje), 1) AS promedio_puntaje,
               COUNT(DISTINCT CASE WHEN rc.requiere_seguimiento_dece = TRUE THEN rc.id END)
                 AS registros_seguimiento
        FROM aulas a
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        LEFT JOIN registros_conducta rc ON rc.aula_id = a.id
        WHERE {where_sql}
        GROUP BY a.id, a.nombre, a.nivel, a.periodo_lectivo
        ORDER BY a.nombre ASC
    """

    categorias_sql = f"""
        SELECT cc.id, cc.nombre,
               COUNT(rcf.id) AS total_registros,
               ROUND(AVG(rcf.puntaje), 1) AS promedio_puntaje
        FROM categorias_conducta cc
        LEFT JOIN (
            SELECT rc.id, rc.categoria_id, rc.puntaje
            FROM registros_conducta rc
            INNER JOIN aulas a ON a.id = rc.aula_id
            WHERE {where_sql}
        ) rcf ON rcf.categoria_id = cc.id
        WHERE cc.activa = TRUE
        GROUP BY cc.id, cc.nombre
        ORDER BY cc.id ASC
    """

    async with get_connection() as conn:
        au_cur = await conn.execute(aulas_sql, tuple(params))
        por_aula = await au_cur.fetchall()
        cat_cur = await conn.execute(categorias_sql, tuple(params))
        por_categoria = await cat_cur.fetchall()

    for row in [*por_aula, *por_categoria]:
        if row.get("promedio_puntaje") is not None:
            row["promedio_puntaje"] = float(row["promedio_puntaje"])
        else:
            row["promedio_puntaje"] = 0.0

    return {"porAula": por_aula, "porCategoria": por_categoria}

