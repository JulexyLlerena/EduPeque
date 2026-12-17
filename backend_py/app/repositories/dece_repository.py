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


async def list_aulas_basicas() -> list[dict[str, Any]]:
    sql = """
        SELECT id, nombre, nivel, periodo_lectivo
        FROM aulas
        WHERE activa = TRUE
        ORDER BY nivel ASC, nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def list_casos_abiertos() -> list[dict[str, Any]]:
    sql = """
        SELECT sd.id, sd.alumno_id, sd.estado, sd.fecha_apertura, sd.fecha_actualizacion,
               al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
               al.avatar_codigo,
               au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel
        FROM seguimientos_dece sd
        INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        WHERE sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
        ORDER BY CASE sd.estado
                   WHEN 'PENDIENTE_REVISION' THEN 1
                   ELSE 2
                 END,
                 sd.fecha_actualizacion DESC, sd.id DESC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def list_personal_dece_activo() -> list[dict[str, Any]]:
    sql = """
        SELECT pd.id, pd.cargo,
               CONCAT(u.nombres, ' ', u.apellidos) AS nombre_completo
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        WHERE pd.activo = TRUE AND u.activo = TRUE
        ORDER BY u.apellidos ASC, u.nombres ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def get_observaciones_kpis() -> dict[str, int]:
    sql = """
        SELECT
          COUNT(*)::int AS total_observaciones,
          COUNT(
            CASE WHEN NULLIF(TRIM(COALESCE(od.proximo_paso, '')), '') IS NOT NULL THEN 1 END
          )::int AS con_proximo_paso,
          COUNT(DISTINCT od.seguimiento_id)::int AS casos_con_observaciones,
          COUNT(
            CASE WHEN od.fecha_observacion >= NOW() - INTERVAL '7 days' THEN 1 END
          )::int AS ultimos_7_dias
        FROM observaciones_dece od
        INNER JOIN seguimientos_dece sd ON sd.id = od.seguimiento_id
        INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        row = await cur.fetchone() or {}
    return {
        "totalObservaciones": int(row.get("total_observaciones") or 0),
        "conProximoPaso": int(row.get("con_proximo_paso") or 0),
        "casosConObservaciones": int(row.get("casos_con_observaciones") or 0),
        "ultimos7Dias": int(row.get("ultimos_7_dias") or 0),
    }


def _build_observaciones_where(
    aula_id: int | None = None,
    estado: str | None = None,
    personal_dece_id: int | None = None,
    search: str = "",
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    solo_con_proximo_paso: bool = False,
) -> tuple[str, list[Any]]:
    where_clauses = ["al.activo = TRUE"]
    params: list[Any] = []

    if aula_id:
        params.append(aula_id)
        where_clauses.append("au.id = %s")
    if estado:
        params.append(estado)
        where_clauses.append("sd.estado = %s")
    if personal_dece_id:
        params.append(personal_dece_id)
        where_clauses.append("od.personal_dece_id = %s")
    if fecha_inicio:
        params.append(fecha_inicio)
        where_clauses.append("od.fecha_observacion::date >= %s::date")
    if fecha_fin:
        params.append(fecha_fin)
        where_clauses.append("od.fecha_observacion::date <= %s::date")
    if solo_con_proximo_paso:
        where_clauses.append("NULLIF(TRIM(COALESCE(od.proximo_paso, '')), '') IS NOT NULL")
    if search:
        like = f"%{search}%"
        params.extend([like, like, like, like, like, like])
        where_clauses.append(
            "(CONCAT(al.nombres, ' ', al.apellidos) ILIKE %s "
            "OR od.nota_interna ILIKE %s "
            "OR COALESCE(od.proximo_paso, '') ILIKE %s "
            "OR CONCAT(u.nombres, ' ', u.apellidos) ILIKE %s "
            "OR COALESCE(au.nombre, '') ILIKE %s "
            "OR COALESCE(au.nivel, '') ILIKE %s)"
        )

    return " AND ".join(where_clauses), params


async def list_observaciones_panel(
    aula_id: int | None = None,
    estado: str | None = None,
    personal_dece_id: int | None = None,
    search: str = "",
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    solo_con_proximo_paso: bool = False,
    page: int = 1,
    page_size: int = 8,
) -> dict[str, Any]:
    where_sql, params = _build_observaciones_where(
        aula_id=aula_id,
        estado=estado,
        personal_dece_id=personal_dece_id,
        search=search,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        solo_con_proximo_paso=solo_con_proximo_paso,
    )

    base_from = """
        FROM observaciones_dece od
        INNER JOIN seguimientos_dece sd ON sd.id = od.seguimiento_id
        INNER JOIN alumnos al ON al.id = sd.alumno_id
        INNER JOIN personal_dece pd ON pd.id = od.personal_dece_id
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
    """
    count_sql = f"SELECT COUNT(*)::int AS total {base_from} WHERE {where_sql}"

    async with get_connection() as conn:
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        total_pages = max(1, (total + page_size - 1) // page_size)
        safe_page = min(page, total_pages)
        offset = (safe_page - 1) * page_size

        items_sql = f"""
            SELECT od.id, od.seguimiento_id, od.personal_dece_id, od.nota_interna,
                   od.proximo_paso, od.fecha_observacion,
                   pd.cargo AS autor_cargo,
                   CONCAT(u.nombres, ' ', u.apellidos) AS autor_nombre,
                   sd.estado AS caso_estado,
                   al.id AS alumno_id, al.nombres AS alumno_nombres,
                   al.apellidos AS alumno_apellidos, al.avatar_codigo,
                   au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel
            {base_from}
            WHERE {where_sql}
            ORDER BY od.fecha_observacion DESC, od.id DESC
            LIMIT %s OFFSET %s
        """
        cur = await conn.execute(items_sql, tuple([*params, page_size, offset]))
        items = await cur.fetchall()

    return {
        "total": total,
        "page": safe_page,
        "pageSize": page_size,
        "totalPages": total_pages,
        "items": items,
    }


async def list_reportes_catalogos() -> dict[str, list[str]]:
    sql_periodos = """
        SELECT DISTINCT periodo_lectivo
        FROM aulas
        WHERE activa = TRUE
        ORDER BY periodo_lectivo DESC
    """
    sql_niveles = """
        SELECT DISTINCT nivel
        FROM aulas
        WHERE activa = TRUE
        ORDER BY nivel ASC
    """
    async with get_connection() as conn:
        cur_p = await conn.execute(sql_periodos)
        periodos_rows = await cur_p.fetchall()
        cur_n = await conn.execute(sql_niveles)
        niveles_rows = await cur_n.fetchall()
    return {
        "periodos": [r["periodo_lectivo"] for r in periodos_rows if r.get("periodo_lectivo")],
        "niveles": [r["nivel"] for r in niveles_rows if r.get("nivel")],
    }


async def get_reportes_por_aula_and_kpis(
    periodo_lectivo: str | None = None,
    nivel: str | None = None,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
) -> dict[str, Any]:
    params = (periodo_lectivo, nivel, fecha_inicio, fecha_fin)
    sql_aulas = """
        WITH casos_filtrados AS (
          SELECT sd.id, sd.estado, m.aula_id, rc.puntaje
          FROM seguimientos_dece sd
          INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
          INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
          LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
          WHERE (%s::date IS NULL OR sd.fecha_apertura::date >= %s::date)
            AND (%s::date IS NULL OR sd.fecha_apertura::date <= %s::date)
        ),
        obs_por_caso AS (
          SELECT seguimiento_id, COUNT(*)::int AS total_obs
          FROM observaciones_dece
          GROUP BY seguimiento_id
        )
        SELECT a.id AS aula_id,
               a.nombre AS aula_nombre,
               a.nivel AS aula_nivel,
               a.periodo_lectivo,
               COUNT(cf.id)::int AS total_casos,
               COUNT(CASE WHEN cf.estado = 'PENDIENTE_REVISION' THEN 1 END)::int
                 AS pendientes_revision,
               COUNT(CASE WHEN cf.estado = 'EN_ACOMPANAMIENTO' THEN 1 END)::int
                 AS en_acompanamiento,
               COUNT(CASE WHEN cf.estado = 'CERRADO' THEN 1 END)::int AS cerrados,
               COALESCE(SUM(COALESCE(opc.total_obs, 0)), 0)::int AS total_observaciones,
               ROUND(AVG(cf.puntaje), 1) AS promedio_puntaje
        FROM aulas a
        LEFT JOIN casos_filtrados cf ON cf.aula_id = a.id
        LEFT JOIN obs_por_caso opc ON opc.seguimiento_id = cf.id
        WHERE a.activa = TRUE
          AND (%s::varchar IS NULL OR a.periodo_lectivo = %s)
          AND (%s::varchar IS NULL OR a.nivel = %s)
        GROUP BY a.id, a.nombre, a.nivel, a.periodo_lectivo
        ORDER BY total_casos DESC, a.nivel ASC, a.nombre ASC
    """
    sql_kpis = """
        WITH casos_alcance AS (
          SELECT sd.id, sd.estado, rc.puntaje
          FROM seguimientos_dece sd
          INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
          INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
          INNER JOIN aulas a ON a.id = m.aula_id AND a.activa = TRUE
          LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
          WHERE (%s::varchar IS NULL OR a.periodo_lectivo = %s)
            AND (%s::varchar IS NULL OR a.nivel = %s)
            AND (%s::date IS NULL OR sd.fecha_apertura::date >= %s::date)
            AND (%s::date IS NULL OR sd.fecha_apertura::date <= %s::date)
        )
        SELECT COUNT(*)::int AS total_casos,
               COUNT(CASE WHEN estado = 'PENDIENTE_REVISION' THEN 1 END)::int
                 AS pendiente_revision,
               COUNT(CASE WHEN estado = 'EN_ACOMPANAMIENTO' THEN 1 END)::int
                 AS en_acompanamiento,
               COUNT(CASE WHEN estado = 'CERRADO' THEN 1 END)::int AS cerrados,
               ROUND(AVG(puntaje), 1) AS promedio_conductual,
               (SELECT COUNT(*)::int
                FROM observaciones_dece od
                WHERE od.seguimiento_id IN (SELECT id FROM casos_alcance))
                 AS total_observaciones
        FROM casos_alcance
    """
    aulas_params = (
        fecha_inicio,
        fecha_inicio,
        fecha_fin,
        fecha_fin,
        periodo_lectivo,
        periodo_lectivo,
        nivel,
        nivel,
    )
    kpis_params = (
        periodo_lectivo,
        periodo_lectivo,
        nivel,
        nivel,
        fecha_inicio,
        fecha_inicio,
        fecha_fin,
        fecha_fin,
    )
    async with get_connection() as conn:
        cur_a = await conn.execute(sql_aulas, aulas_params)
        aulas_rows = await cur_a.fetchall()
        cur_k = await conn.execute(sql_kpis, kpis_params)
        k = await cur_k.fetchone() or {}

    del params
    for row in aulas_rows:
        if row.get("promedio_puntaje") is not None:
            row["promedio_puntaje"] = float(row["promedio_puntaje"])

    total_casos = int(k.get("total_casos") or 0)
    cerrados = int(k.get("cerrados") or 0)
    pendiente_revision = int(k.get("pendiente_revision") or 0)
    en_acompanamiento = int(k.get("en_acompanamiento") or 0)
    prom = k.get("promedio_conductual")

    return {
        "kpis": {
            "totalCasos": total_casos,
            "casosActivos": pendiente_revision + en_acompanamiento,
            "pendienteRevision": pendiente_revision,
            "enAcompanamiento": en_acompanamiento,
            "cerrados": cerrados,
            "tasaCierrePorcentaje": round((cerrados / total_casos) * 100) if total_casos > 0 else 0,
            "totalObservaciones": int(k.get("total_observaciones") or 0),
            "promedioConductual": float(prom) if prom is not None else None,
        },
        "porAula": aulas_rows,
    }


async def get_reportes_por_categoria_and_orientador(
    periodo_lectivo: str | None = None,
    nivel: str | None = None,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
) -> dict[str, Any]:
    filter_params = (
        periodo_lectivo,
        periodo_lectivo,
        nivel,
        nivel,
        fecha_inicio,
        fecha_inicio,
        fecha_fin,
        fecha_fin,
    )
    sql_cat = """
        WITH rc_filtrado AS (
          SELECT rc.id, rc.categoria_id, rc.alumno_id, rc.puntaje
          FROM registros_conducta rc
          INNER JOIN alumnos al ON al.id = rc.alumno_id AND al.activo = TRUE
          INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
          INNER JOIN aulas a ON a.id = m.aula_id AND a.activa = TRUE
          WHERE rc.requiere_seguimiento_dece = TRUE
            AND (%s::varchar IS NULL OR a.periodo_lectivo = %s)
            AND (%s::varchar IS NULL OR a.nivel = %s)
            AND (%s::date IS NULL OR rc.fecha_registro::date >= %s::date)
            AND (%s::date IS NULL OR rc.fecha_registro::date <= %s::date)
        )
        SELECT cc.id AS categoria_id,
               cc.nombre AS categoria_nombre,
               COUNT(rf.id)::int AS total_registros_derivados,
               COUNT(DISTINCT rf.alumno_id)::int AS alumnos_unicos,
               ROUND(AVG(rf.puntaje), 1) AS promedio_puntaje
        FROM categorias_conducta cc
        LEFT JOIN rc_filtrado rf ON rf.categoria_id = cc.id
        WHERE cc.activa = TRUE
        GROUP BY cc.id, cc.nombre
        ORDER BY total_registros_derivados DESC, cc.nombre ASC
    """
    sql_ori = """
        WITH od_filtrado AS (
          SELECT od.id, od.personal_dece_id, od.seguimiento_id, od.proximo_paso
          FROM observaciones_dece od
          INNER JOIN seguimientos_dece sd ON sd.id = od.seguimiento_id
          INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
          INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
          INNER JOIN aulas a ON a.id = m.aula_id AND a.activa = TRUE
          WHERE (%s::varchar IS NULL OR a.periodo_lectivo = %s)
            AND (%s::varchar IS NULL OR a.nivel = %s)
            AND (%s::date IS NULL OR od.fecha_observacion::date >= %s::date)
            AND (%s::date IS NULL OR od.fecha_observacion::date <= %s::date)
        )
        SELECT pd.id AS personal_dece_id,
               pd.cargo,
               CONCAT(u.nombres, ' ', u.apellidos) AS nombre_completo,
               COUNT(of.id)::int AS total_observaciones,
               COUNT(DISTINCT of.seguimiento_id)::int AS casos_atendidos,
               COUNT(
                 CASE WHEN NULLIF(TRIM(COALESCE(of.proximo_paso, '')), '') IS NOT NULL THEN 1 END
               )::int AS con_proximo_paso
        FROM personal_dece pd
        INNER JOIN usuarios u ON u.id = pd.usuario_id
        LEFT JOIN od_filtrado of ON of.personal_dece_id = pd.id
        WHERE pd.activo = TRUE AND u.activo = TRUE
        GROUP BY pd.id, pd.cargo, u.nombres, u.apellidos
        ORDER BY total_observaciones DESC, u.apellidos ASC
    """
    sql_prio = """
        SELECT sd.id,
               sd.estado,
               sd.fecha_apertura,
               al.nombres AS alumno_nombres,
               al.apellidos AS alumno_apellidos,
               a.nombre AS aula_nombre,
               a.nivel AS aula_nivel,
               cc.nombre AS ultima_categoria,
               rc.puntaje AS ultimo_puntaje,
               (SELECT COUNT(*)::int
                FROM registros_conducta rc2
                WHERE rc2.alumno_id = sd.alumno_id AND rc2.requiere_seguimiento_dece = TRUE)
                 AS total_registros_marcados
        FROM seguimientos_dece sd
        INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
        INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        INNER JOIN aulas a ON a.id = m.aula_id AND a.activa = TRUE
        LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
        LEFT JOIN categorias_conducta cc ON cc.id = rc.categoria_id
        WHERE sd.estado = 'PENDIENTE_REVISION'
          AND (%s::varchar IS NULL OR a.periodo_lectivo = %s)
          AND (%s::varchar IS NULL OR a.nivel = %s)
          AND (%s::date IS NULL OR sd.fecha_apertura::date >= %s::date)
          AND (%s::date IS NULL OR sd.fecha_apertura::date <= %s::date)
        ORDER BY total_registros_marcados DESC, sd.fecha_apertura ASC, sd.id ASC
        LIMIT 10
    """
    async with get_connection() as conn:
        cur_c = await conn.execute(sql_cat, filter_params)
        cat_rows = await cur_c.fetchall()
        cur_o = await conn.execute(sql_ori, filter_params)
        ori_rows = await cur_o.fetchall()
        cur_p = await conn.execute(sql_prio, filter_params)
        prio_rows = await cur_p.fetchall()

    for row in cat_rows:
        if row.get("promedio_puntaje") is not None:
            row["promedio_puntaje"] = float(row["promedio_puntaje"])

    return {
        "porCategoria": cat_rows,
        "porOrientador": ori_rows,
        "casosPrioritarios": prio_rows,
    }
