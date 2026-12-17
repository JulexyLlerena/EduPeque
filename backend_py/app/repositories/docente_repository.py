from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from app.core.database import get_connection, transaction
from app.core.exceptions import AppError

_CACHED_FULL_003_CAPS: dict[str, bool] | None = None


async def _detect_conducta_capabilities(conn: Any | None = None) -> dict[str, bool]:
    global _CACHED_FULL_003_CAPS
    if _CACHED_FULL_003_CAPS is not None:
        return _CACHED_FULL_003_CAPS

    sql = """
        SELECT
          to_regclass('public.estados_conducta_aula') IS NOT NULL AS has_estados_table,
          to_regclass('public.historial_estados_conducta_aula') IS NOT NULL
            AS has_historial_estados_table,
          EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'registros_conducta'
              AND column_name = 'sesion_evaluacion_id'
          ) AS has_sesion_col,
          EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'registros_conducta'
              AND column_name = 'idempotency_key'
          ) AS has_idemp_col,
          EXISTS (
            SELECT 1 FROM pg_proc
            WHERE proname = 'sp_registrar_conducta_y_derivacion'
              AND pronargs >= 13
          ) AS has_sp_conducta_v2,
          EXISTS (
            SELECT 1 FROM pg_proc
            WHERE proname = 'sp_actualizar_estado_conducta_aula'
          ) AS has_sp_estado
    """
    if conn is not None:
        cur = await conn.execute(sql)
        row = await cur.fetchone() or {}
    else:
        async with get_connection() as local_conn:
            cur = await local_conn.execute(sql)
            row = await cur.fetchone() or {}

    caps = {
        "has_estados_table": bool(row.get("has_estados_table")),
        "has_historial_estados_table": bool(row.get("has_historial_estados_table")),
        "has_sesion_col": bool(row.get("has_sesion_col")),
        "has_idemp_col": bool(row.get("has_idemp_col")),
        "has_sp_conducta_v2": bool(row.get("has_sp_conducta_v2")),
        "has_sp_estado": bool(row.get("has_sp_estado")),
    }
    if all(caps.values()):
        _CACHED_FULL_003_CAPS = caps
    return caps


def reset_conducta_capabilities_cache() -> None:
    global _CACHED_FULL_003_CAPS
    _CACHED_FULL_003_CAPS = None


async def find_aulas_assigned_to_docente(docente_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa,
               ad.es_titular, ad.fecha_asignacion,
               COUNT(DISTINCT CASE WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN m.alumno_id END)
                 AS total_alumnos
        FROM asignaciones_docente ad
        INNER JOIN aulas a ON a.id = ad.aula_id
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        WHERE ad.docente_id = %s AND ad.activo = TRUE AND a.activa = TRUE
        GROUP BY a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa,
                 ad.es_titular, ad.fecha_asignacion
        ORDER BY a.nivel ASC, a.curso ASC NULLS LAST, a.paralelo ASC NULLS LAST, a.nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (docente_id,))
        return await cur.fetchall()


async def find_all_active_aulas() -> list[dict[str, Any]]:
    sql = """
        SELECT a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa,
               COUNT(DISTINCT CASE WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN m.alumno_id END)
                 AS total_alumnos
        FROM aulas a
        LEFT JOIN matriculas m ON m.aula_id = a.id
        LEFT JOIN alumnos al ON al.id = m.alumno_id
        WHERE a.activa = TRUE
        GROUP BY a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo, a.capacidad, a.activa
        ORDER BY a.periodo_lectivo DESC, a.nivel ASC, a.curso ASC NULLS LAST,
                 a.paralelo ASC NULLS LAST, a.nombre ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def get_aula_kpis(aula_id: int) -> dict[str, int]:
    return await get_multi_aulas_kpis([aula_id])


async def get_multi_aulas_kpis(aula_ids: list[int]) -> dict[str, int]:
    if not aula_ids:
        return {"alumnosEnAula": 0, "registrosHoy": 0, "enSeguimiento": 0}
    sql = """
        SELECT
          (SELECT COUNT(DISTINCT m.alumno_id)
           FROM matriculas m
           INNER JOIN alumnos al ON al.id = m.alumno_id
           WHERE m.aula_id = ANY(%s) AND m.estado = 'ACTIVA' AND al.activo = TRUE)
             AS alumnos_en_aula,
          (SELECT COUNT(*)
           FROM registros_conducta rc
           WHERE rc.aula_id = ANY(%s) AND rc.fecha_registro::DATE = CURRENT_DATE)
             AS registros_hoy,
          (SELECT COUNT(DISTINCT sd.alumno_id)
           FROM seguimientos_dece sd
           INNER JOIN matriculas m ON m.alumno_id = sd.alumno_id AND m.estado = 'ACTIVA'
           INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
           WHERE m.aula_id = ANY(%s) AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO'))
             AS en_seguimiento
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (aula_ids, aula_ids, aula_ids))
        row = await cur.fetchone() or {}
    return {
        "alumnosEnAula": int(row.get("alumnos_en_aula") or 0),
        "registrosHoy": int(row.get("registros_hoy") or 0),
        "enSeguimiento": int(row.get("en_seguimiento") or 0),
    }


async def find_alumnos_by_aula(
    aula_id: int | None = None,
    search: str = "",
    filtro: str = "todos",
    page: int = 1,
    page_size: int = 6,
    aula_ids: list[int] | None = None,
    curso: str = "",
    paralelo: str = "",
) -> dict[str, Any]:
    params: list[Any] = []
    where_clauses = ["m.estado = 'ACTIVA'", "al.activo = TRUE"]

    if aula_id is not None:
        params.append(aula_id)
        where_clauses.append("m.aula_id = %s")
    elif aula_ids is not None:
        if not aula_ids:
            return {"total": 0, "items": []}
        params.append(aula_ids)
        where_clauses.append("m.aula_id = ANY(%s)")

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

    if curso.strip():
        params.append(curso.strip())
        where_clauses.append("LOWER(TRIM(COALESCE(au.curso, ''))) = LOWER(%s)")

    if paralelo.strip():
        params.append(paralelo.strip())
        where_clauses.append("UPPER(TRIM(COALESCE(au.paralelo, ''))) = UPPER(%s)")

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
        INNER JOIN aulas au ON au.id = m.aula_id
        WHERE {where_sql}
    """
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if caps["has_estados_table"]:
            items_sql = f"""
                SELECT al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                       al.fecha_nacimiento,
                       fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                       al.avatar_codigo,
                       m.aula_id,
                       au.nombre AS aula_nombre, au.nivel AS aula_nivel,
                       au.curso AS aula_curso, au.paralelo AS aula_paralelo,
                       COUNT(rc.id) AS total_registros,
                       EXISTS (
                         SELECT 1 FROM seguimientos_dece sd
                         WHERE sd.alumno_id = al.id
                           AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                       ) AS requiere_seguimiento,
                       eca.estado_actual::text AS estado_conducta_actual,
                       eca.observacion_estado AS estado_conducta_observacion,
                       eca.updated_at AS estado_conducta_actualizado_en,
                       eca.ultima_revision_jornada,
                       eca.ultimo_tipo_revision,
                       CASE
                         WHEN eca.ultima_revision_jornada = CURRENT_DATE
                              AND eca.ultimo_tipo_revision = 'ACTUALIZADO' THEN 'ACTUALIZADO'
                         WHEN eca.ultima_revision_jornada = CURRENT_DATE
                              AND eca.ultimo_tipo_revision = 'MANTENIDO' THEN 'MANTENIDO'
                         WHEN EXISTS (
                           SELECT 1 FROM registros_conducta rch
                           WHERE rch.alumno_id = al.id
                             AND rch.aula_id = m.aula_id
                             AND rch.fecha_registro::DATE = CURRENT_DATE
                         ) THEN 'OBSERVADO'
                         ELSE 'PENDIENTE'
                       END AS revision_hoy_estado
                FROM alumnos al
                INNER JOIN matriculas m ON m.alumno_id = al.id
                INNER JOIN aulas au ON au.id = m.aula_id
                LEFT JOIN registros_conducta rc
                  ON rc.alumno_id = al.id AND rc.aula_id = m.aula_id
                LEFT JOIN estados_conducta_aula eca
                  ON eca.alumno_id = al.id AND eca.aula_id = m.aula_id
                WHERE {where_sql}
                GROUP BY al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                         al.fecha_nacimiento, al.avatar_codigo,
                         m.aula_id, au.nombre, au.nivel, au.curso, au.paralelo,
                         eca.estado_actual, eca.observacion_estado, eca.updated_at,
                         eca.ultima_revision_jornada, eca.ultimo_tipo_revision
                ORDER BY al.apellidos ASC, al.nombres ASC
                LIMIT %s OFFSET %s
            """
        else:
            items_sql = f"""
                SELECT al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                       al.fecha_nacimiento,
                       fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                       al.avatar_codigo,
                       m.aula_id,
                       au.nombre AS aula_nombre, au.nivel AS aula_nivel,
                       au.curso AS aula_curso, au.paralelo AS aula_paralelo,
                       COUNT(rc.id) AS total_registros,
                       EXISTS (
                         SELECT 1 FROM seguimientos_dece sd
                         WHERE sd.alumno_id = al.id
                           AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                       ) AS requiere_seguimiento,
                       NULL::text AS estado_conducta_actual,
                       NULL::text AS estado_conducta_observacion,
                       NULL::timestamptz AS estado_conducta_actualizado_en,
                       NULL::date AS ultima_revision_jornada,
                       NULL::text AS ultimo_tipo_revision,
                       CASE
                         WHEN EXISTS (
                           SELECT 1 FROM registros_conducta rch
                           WHERE rch.alumno_id = al.id
                             AND rch.aula_id = m.aula_id
                             AND rch.fecha_registro::DATE = CURRENT_DATE
                         ) THEN 'OBSERVADO'
                         ELSE 'PENDIENTE'
                       END AS revision_hoy_estado
                FROM alumnos al
                INNER JOIN matriculas m ON m.alumno_id = al.id
                INNER JOIN aulas au ON au.id = m.aula_id
                LEFT JOIN registros_conducta rc
                  ON rc.alumno_id = al.id AND rc.aula_id = m.aula_id
                WHERE {where_sql}
                GROUP BY al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                         al.fecha_nacimiento, al.avatar_codigo,
                         m.aula_id, au.nombre, au.nivel, au.curso, au.paralelo
                ORDER BY al.apellidos ASC, al.nombres ASC
                LIMIT %s OFFSET %s
            """
        count_cur = await conn.execute(count_sql, tuple(params))
        count_row = await count_cur.fetchone() or {}
        items_cur = await conn.execute(items_sql, (*params, page_size, offset))
        items = await items_cur.fetchall()

    return {"total": int(count_row.get("total") or 0), "items": items}


async def find_alumno_by_id_with_aula(alumno_id: int) -> dict[str, Any] | None:
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if caps["has_estados_table"]:
            sql = """
                SELECT al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                       al.fecha_nacimiento,
                       fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                       al.avatar_codigo, al.nivel_explorador, al.puntos_aventura, al.activo,
                       m.id AS matricula_id, m.aula_id, m.fecha_matricula,
                       au.nombre AS aula_nombre, au.nivel AS aula_nivel,
                       au.curso AS aula_curso, au.paralelo AS aula_paralelo, au.periodo_lectivo,
                       eca.estado_actual::text AS estado_conducta_actual,
                       eca.observacion_estado AS estado_conducta_observacion,
                       eca.updated_at AS estado_conducta_actualizado_en,
                       EXISTS (
                         SELECT 1 FROM seguimientos_dece sd
                         WHERE sd.alumno_id = al.id
                           AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                       ) AS en_seguimiento
                FROM alumnos al
                LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
                LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
                LEFT JOIN estados_conducta_aula eca
                  ON eca.alumno_id = al.id AND eca.aula_id = m.aula_id
                WHERE al.id = %s
                LIMIT 1
            """
        else:
            sql = """
                SELECT al.id, al.nombres, al.apellidos, al.cedula, al.genero, al.ciudad,
                       al.fecha_nacimiento,
                       fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                       al.avatar_codigo, al.nivel_explorador, al.puntos_aventura, al.activo,
                       m.id AS matricula_id, m.aula_id, m.fecha_matricula,
                       au.nombre AS aula_nombre, au.nivel AS aula_nivel,
                       au.curso AS aula_curso, au.paralelo AS aula_paralelo, au.periodo_lectivo,
                       NULL::text AS estado_conducta_actual,
                       NULL::text AS estado_conducta_observacion,
                       NULL::timestamptz AS estado_conducta_actualizado_en,
                       EXISTS (
                         SELECT 1 FROM seguimientos_dece sd
                         WHERE sd.alumno_id = al.id
                           AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                       ) AS en_seguimiento
                FROM alumnos al
                LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
                LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
                WHERE al.id = %s
                LIMIT 1
            """
        cur = await conn.execute(sql, (alumno_id,))
        return await cur.fetchone()


async def is_docente_assigned_to_aula(docente_id: int, aula_id: int) -> bool:
    sql = """
        SELECT ad.id
        FROM asignaciones_docente ad
        INNER JOIN aulas a ON a.id = ad.aula_id
        WHERE ad.docente_id = %s AND ad.aula_id = %s AND ad.activo = TRUE AND a.activa = TRUE
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (docente_id, aula_id))
        return (await cur.fetchone()) is not None


async def has_matricula_in_aula(
    alumno_id: int, aula_id: int, only_active: bool = False
) -> bool:
    status_sql = "AND m.estado = 'ACTIVA'" if only_active else ""
    sql = f"""
        SELECT m.id
        FROM matriculas m
        INNER JOIN alumnos al ON al.id = m.alumno_id
        INNER JOIN aulas au ON au.id = m.aula_id
        WHERE m.alumno_id = %s AND m.aula_id = %s
          AND al.activo = TRUE AND au.activa = TRUE
          {status_sql}
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (alumno_id, aula_id))
        return (await cur.fetchone()) is not None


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
    idempotency_key: str | None = None,
    sesion_evaluacion_id: UUID | None = None,
) -> dict[str, Any]:
    clean_key = idempotency_key.strip()[:64] if idempotency_key and idempotency_key.strip() else None
    async with transaction() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if caps["has_sp_conducta_v2"] and caps["has_sesion_col"] and caps["has_idemp_col"]:
            sql_v2 = """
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
                    NULL::BIGINT,
                    %s::VARCHAR,
                    FALSE::BOOLEAN,
                    %s::UUID
                )
            """
            cur = await conn.execute(
                sql_v2,
                (
                    alumno_id,
                    aula_id,
                    docente_id,
                    categoria_id,
                    puntaje,
                    observacion,
                    bool(requiere_seguimiento_dece),
                    clean_key,
                    sesion_evaluacion_id,
                ),
            )
            row = await cur.fetchone()
            reg_id = int(row["out_registro_id"])
            meta_cur = await conn.execute(
                "SELECT fecha_registro, sesion_evaluacion_id FROM registros_conducta WHERE id = %s",
                (reg_id,),
            )
            meta = await meta_cur.fetchone() or {}
            return {
                "id": reg_id,
                "seguimientoId": row.get("out_seguimiento_id"),
                "duplicado": bool(row.get("out_duplicado")),
                "fechaRegistro": meta.get("fecha_registro"),
                "sesionEvaluacionId": (
                    str(meta["sesion_evaluacion_id"])
                    if meta.get("sesion_evaluacion_id")
                    else None
                ),
            }

        # Esquema anterior a migración 003: SP de 10 parámetros + dedup de 5 s
        dup_cur = await conn.execute(
            """
            SELECT id, fecha_registro
            FROM registros_conducta
            WHERE docente_id = %s AND alumno_id = %s AND aula_id = %s
              AND categoria_id = %s AND puntaje = %s AND observacion = %s
              AND requiere_seguimiento_dece = %s
              AND fecha_registro >= NOW() - INTERVAL '5 seconds'
            ORDER BY id DESC LIMIT 1
            """,
            (
                docente_id,
                alumno_id,
                aula_id,
                categoria_id,
                puntaje,
                observacion,
                bool(requiere_seguimiento_dece),
            ),
        )
        dup_row = await dup_cur.fetchone()
        if dup_row:
            return {
                "id": int(dup_row["id"]),
                "seguimientoId": None,
                "duplicado": True,
                "fechaRegistro": dup_row["fecha_registro"],
                "sesionEvaluacionId": None,
            }

        cur = await conn.execute(
            """
            CALL sp_registrar_conducta_y_derivacion(
                %s::BIGINT, %s::BIGINT, %s::BIGINT, %s::SMALLINT, %s::SMALLINT,
                %s::VARCHAR, %s::BOOLEAN, NULL::TIMESTAMPTZ, NULL::BIGINT, NULL::BIGINT
            )
            """,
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
        reg_id = int(row["out_registro_id"])
        meta_cur = await conn.execute(
            "SELECT fecha_registro FROM registros_conducta WHERE id = %s",
            (reg_id,),
        )
        meta = await meta_cur.fetchone() or {}
        return {
            "id": reg_id,
            "seguimientoId": row.get("out_seguimiento_id"),
            "duplicado": False,
            "fechaRegistro": meta.get("fecha_registro"),
            "sesionEvaluacionId": None,
        }


async def create_evaluacion_integral_via_sp(
    alumno_id: int,
    aula_id: int,
    docente_id: int,
    evaluaciones: list[dict[str, Any]],
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    clean_key = idempotency_key.strip()[:64] if idempotency_key and idempotency_key.strip() else None
    async with transaction() as conn:
        caps = await _detect_conducta_capabilities(conn)
        use_v2 = caps["has_sp_conducta_v2"] and caps["has_sesion_col"] and caps["has_idemp_col"]

        if use_v2 and clean_key:
            existing_cur = await conn.execute(
                """
                SELECT rc.id, rc.categoria_id, cc.nombre AS categoria_nombre,
                       rc.puntaje, rc.requiere_seguimiento_dece, rc.fecha_registro,
                       rc.sesion_evaluacion_id
                FROM registros_conducta rc
                INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
                WHERE rc.docente_id = %s AND rc.idempotency_key = %s
                ORDER BY rc.id ASC
                """,
                (docente_id, clean_key),
            )
            existing_rows = await existing_cur.fetchall()
            if existing_rows:
                first_row = existing_rows[0]
                return {
                    "sesionEvaluacionId": (
                        str(first_row["sesion_evaluacion_id"])
                        if first_row.get("sesion_evaluacion_id")
                        else None
                    ),
                    "fechaRegistro": first_row["fecha_registro"],
                    "duplicado": True,
                    "registros": [
                        {
                            "id": r["id"],
                            "categoriaId": r["categoria_id"],
                            "categoriaNombre": r["categoria_nombre"],
                            "puntaje": r["puntaje"],
                            "requiereSeguimientoDece": r["requiere_seguimiento_dece"],
                        }
                        for r in existing_rows
                    ],
                }

        now_cur = await conn.execute("SELECT NOW() AS server_now")
        server_now = (await now_cur.fetchone())["server_now"]
        sesion_uuid = uuid4() if use_v2 else None
        created: list[dict[str, Any]] = []
        any_duplicado = False

        if use_v2:
            sql_sp = """
                CALL sp_registrar_conducta_y_derivacion(
                    %s::BIGINT, %s::BIGINT, %s::BIGINT, %s::SMALLINT, %s::SMALLINT,
                    %s::VARCHAR, %s::BOOLEAN, %s::TIMESTAMPTZ, NULL::BIGINT, NULL::BIGINT,
                    %s::VARCHAR, FALSE::BOOLEAN, %s::UUID
                )
            """
            for item in evaluaciones:
                cur = await conn.execute(
                    sql_sp,
                    (
                        alumno_id,
                        aula_id,
                        docente_id,
                        int(item["categoriaId"]),
                        int(item["puntaje"]),
                        item["observacion"],
                        bool(item.get("requiereSeguimientoDece", False)),
                        server_now,
                        clean_key,
                        sesion_uuid,
                    ),
                )
                sp_row = await cur.fetchone()
                if sp_row.get("out_duplicado"):
                    any_duplicado = True
                created.append(
                    {
                        "id": int(sp_row["out_registro_id"]),
                        "categoriaId": int(item["categoriaId"]),
                        "puntaje": int(item["puntaje"]),
                        "requiereSeguimientoDece": bool(
                            item.get("requiereSeguimientoDece", False)
                        ),
                        "seguimientoId": sp_row.get("out_seguimiento_id"),
                    }
                )
        else:
            sql_v1 = """
                CALL sp_registrar_conducta_y_derivacion(
                    %s::BIGINT, %s::BIGINT, %s::BIGINT, %s::SMALLINT, %s::SMALLINT,
                    %s::VARCHAR, %s::BOOLEAN, %s::TIMESTAMPTZ, NULL::BIGINT, NULL::BIGINT
                )
            """
            for item in evaluaciones:
                cur = await conn.execute(
                    sql_v1,
                    (
                        alumno_id,
                        aula_id,
                        docente_id,
                        int(item["categoriaId"]),
                        int(item["puntaje"]),
                        item["observacion"],
                        bool(item.get("requiereSeguimientoDece", False)),
                        server_now,
                    ),
                )
                sp_row = await cur.fetchone()
                created.append(
                    {
                        "id": int(sp_row["out_registro_id"]),
                        "categoriaId": int(item["categoriaId"]),
                        "puntaje": int(item["puntaje"]),
                        "requiereSeguimientoDece": bool(
                            item.get("requiereSeguimientoDece", False)
                        ),
                        "seguimientoId": sp_row.get("out_seguimiento_id"),
                    }
                )

    return {
        "sesionEvaluacionId": str(sesion_uuid) if sesion_uuid else None,
        "fechaRegistro": server_now,
        "duplicado": any_duplicado,
        "registros": created,
    }


async def get_conducta_reciente_alumno(
    alumno_id: int, aula_id: int | None = None, limit: int = 8
) -> list[dict[str, Any]]:
    params: list[Any] = [alumno_id]
    aula_sql = ""
    if aula_id:
        params.append(aula_id)
        aula_sql = "AND rc.aula_id = %s"
    params.append(limit)
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        sesion_expr = (
            "rc.sesion_evaluacion_id::text" if caps["has_sesion_col"] else "NULL::text"
        )
        sql = f"""
            SELECT rc.id, rc.aula_id, au.nombre AS aula_nombre,
                   rc.puntaje, rc.observacion, rc.requiere_seguimiento_dece,
                   rc.fecha_registro, {sesion_expr} AS sesion_evaluacion_id,
                   cc.id AS categoria_id, cc.nombre AS categoria_nombre,
                   CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre
            FROM registros_conducta rc
            INNER JOIN aulas au ON au.id = rc.aula_id
            INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
            INNER JOIN docentes d ON d.id = rc.docente_id
            INNER JOIN usuarios u ON u.id = d.usuario_id
            WHERE rc.alumno_id = %s {aula_sql}
            ORDER BY rc.fecha_registro DESC, rc.id DESC
            LIMIT %s
        """
        cur = await conn.execute(sql, tuple(params))
        return await cur.fetchall()


async def get_estado_conducta_aula_and_historial(
    alumno_id: int, aula_id: int
) -> dict[str, Any]:
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if not (caps["has_estados_table"] and caps["has_historial_estados_table"]):
            return {
                "estadoActual": None,
                "historialEstados": [],
                "migracionPendiente": True,
            }

        estado_sql = """
            SELECT eca.id, eca.alumno_id, eca.aula_id,
                   eca.estado_actual::text AS estado_actual,
                   eca.observacion_estado,
                   eca.ultima_revision_jornada,
                   eca.ultimo_tipo_revision,
                   eca.created_at, eca.updated_at,
                   CONCAT(u_upd.nombres, ' ', u_upd.apellidos) AS actualizado_por_nombre,
                   CONCAT(u_mant.nombres, ' ', u_mant.apellidos) AS mantenido_por_nombre
            FROM estados_conducta_aula eca
            LEFT JOIN docentes d_upd ON d_upd.id = eca.actualizado_por_docente_id
            LEFT JOIN usuarios u_upd ON u_upd.id = d_upd.usuario_id
            LEFT JOIN docentes d_mant ON d_mant.id = eca.ultimo_mantenido_por_docente_id
            LEFT JOIN usuarios u_mant ON u_mant.id = d_mant.usuario_id
            WHERE eca.alumno_id = %s AND eca.aula_id = %s
            LIMIT 1
        """
        hist_sql = """
            SELECT h.id, h.estado_anterior::text AS estado_anterior,
                   h.estado_nuevo::text AS estado_nuevo,
                   h.tipo_accion, h.motivo, h.fecha_cambio,
                   CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre
            FROM historial_estados_conducta_aula h
            INNER JOIN docentes d ON d.id = h.docente_id
            INNER JOIN usuarios u ON u.id = d.usuario_id
            WHERE h.alumno_id = %s AND h.aula_id = %s
            ORDER BY h.fecha_cambio DESC, h.id DESC
            LIMIT 20
        """
        est_cur = await conn.execute(estado_sql, (alumno_id, aula_id))
        estado = await est_cur.fetchone()
        hist_cur = await conn.execute(hist_sql, (alumno_id, aula_id))
        historial = await hist_cur.fetchall()
    return {"estadoActual": estado, "historialEstados": historial, "migracionPendiente": False}


async def update_estado_conducta_aula_via_sp(
    alumno_id: int,
    aula_id: int,
    docente_id: int,
    estado_actual: str | None,
    motivo: str | None,
    tipo_accion: str = "ACTUALIZADO",
) -> dict[str, Any]:
    sql = """
        CALL sp_actualizar_estado_conducta_aula(
            %s::BIGINT,
            %s::BIGINT,
            %s::BIGINT,
            %s::VARCHAR,
            %s::VARCHAR,
            %s::VARCHAR,
            NULL::BIGINT,
            NULL::TIMESTAMPTZ
        )
    """
    async with transaction() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if not (
            caps["has_estados_table"]
            and caps["has_historial_estados_table"]
            and caps["has_sp_estado"]
        ):
            raise AppError(
                503,
                "Falta aplicar la migración 003_conducta_estado_e_idempotencia.sql en "
                "PostgreSQL para guardar y auditar el estado de conducta por aula.",
            )
        cur = await conn.execute(
            sql,
            (alumno_id, aula_id, docente_id, estado_actual, motivo, tipo_accion),
        )
        row = await cur.fetchone()
    return {
        "estadoId": int(row["out_estado_id"]),
        "updatedAt": row["out_updated_at"],
    }


async def get_seguimiento_acompanamiento_aula(aula_id: int) -> dict[str, Any]:
    # IMPORTANTE: nunca consulta ni expone observaciones_dece (notas confidenciales DECE)
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        if caps["has_estados_table"]:
            acompanamiento_sql = """
                SELECT
                  al.id AS alumno_id,
                  al.nombres,
                  al.apellidos,
                  al.cedula,
                  al.avatar_codigo,
                  fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                  sd.id AS seguimiento_dece_id,
                  sd.estado::text AS seguimiento_dece_estado,
                  sd.fecha_actualizacion AS seguimiento_fecha,
                  eca.estado_actual::text AS estado_conducta_actual,
                  eca.ultima_revision_jornada,
                  eca.ultimo_tipo_revision,
                  ult.id AS ultimo_registro_id,
                  ult.puntaje AS ultimo_puntaje,
                  ult.fecha_registro AS ultima_fecha_registro,
                  ult.requiere_seguimiento_dece AS ultimo_requiere_dece,
                  ult.categoria_nombre AS ultima_categoria_nombre,
                  (
                    SELECT COUNT(*)
                    FROM registros_conducta rch
                    WHERE rch.alumno_id = al.id
                      AND rch.aula_id = m.aula_id
                      AND rch.fecha_registro::DATE = CURRENT_DATE
                  ) AS registros_hoy
                FROM matriculas m
                INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
                LEFT JOIN seguimientos_dece sd
                  ON sd.alumno_id = al.id
                  AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                LEFT JOIN estados_conducta_aula eca
                  ON eca.alumno_id = al.id AND eca.aula_id = m.aula_id
                LEFT JOIN LATERAL (
                  SELECT rc.id, rc.puntaje, rc.fecha_registro, rc.requiere_seguimiento_dece,
                         cc.nombre AS categoria_nombre
                  FROM registros_conducta rc
                  INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
                  WHERE rc.alumno_id = al.id AND rc.aula_id = m.aula_id
                  ORDER BY rc.fecha_registro DESC, rc.id DESC
                  LIMIT 1
                ) ult ON TRUE
                WHERE m.aula_id = %s
                  AND m.estado = 'ACTIVA'
                  AND (
                    sd.id IS NOT NULL
                    OR eca.estado_actual IN ('EN_OBSERVACION', 'REQUIERE_APOYO')
                    OR COALESCE(ult.puntaje, 5) <= 2
                    OR COALESCE(ult.requiere_seguimiento_dece, FALSE) = TRUE
                  )
                ORDER BY
                  CASE
                    WHEN sd.estado = 'PENDIENTE_REVISION' THEN 1
                    WHEN sd.estado = 'EN_ACOMPANAMIENTO' THEN 2
                    WHEN eca.estado_actual = 'REQUIERE_APOYO' THEN 3
                    WHEN eca.estado_actual = 'EN_OBSERVACION' THEN 4
                    ELSE 5
                  END,
                  ult.fecha_registro DESC NULLS LAST,
                  al.apellidos ASC,
                  al.nombres ASC
            """
            diario_sql = """
                SELECT
                  COUNT(*) AS total_alumnos,
                  COUNT(*) FILTER (
                    WHERE eca.ultima_revision_jornada = CURRENT_DATE
                      AND eca.ultimo_tipo_revision = 'MANTENIDO'
                  ) AS estado_mantenido_hoy,
                  COUNT(*) FILTER (
                    WHERE eca.ultima_revision_jornada = CURRENT_DATE
                      AND eca.ultimo_tipo_revision = 'ACTUALIZADO'
                  ) AS estado_actualizado_hoy,
                  COUNT(*) FILTER (
                    WHERE EXISTS (
                      SELECT 1 FROM registros_conducta rc
                      WHERE rc.alumno_id = al.id
                        AND rc.aula_id = m.aula_id
                        AND rc.fecha_registro::DATE = CURRENT_DATE
                    )
                  ) AS con_nuevas_observaciones_hoy,
                  COUNT(*) FILTER (
                    WHERE COALESCE(eca.ultima_revision_jornada <> CURRENT_DATE, TRUE)
                      AND NOT EXISTS (
                        SELECT 1 FROM registros_conducta rc
                        WHERE rc.alumno_id = al.id
                          AND rc.aula_id = m.aula_id
                          AND rc.fecha_registro::DATE = CURRENT_DATE
                      )
                  ) AS pendientes_revision_hoy
                FROM matriculas m
                INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
                LEFT JOIN estados_conducta_aula eca
                  ON eca.alumno_id = al.id AND eca.aula_id = m.aula_id
                WHERE m.aula_id = %s AND m.estado = 'ACTIVA'
            """
        else:
            acompanamiento_sql = """
                SELECT
                  al.id AS alumno_id,
                  al.nombres,
                  al.apellidos,
                  al.cedula,
                  al.avatar_codigo,
                  fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
                  sd.id AS seguimiento_dece_id,
                  sd.estado::text AS seguimiento_dece_estado,
                  sd.fecha_actualizacion AS seguimiento_fecha,
                  NULL::text AS estado_conducta_actual,
                  NULL::date AS ultima_revision_jornada,
                  NULL::text AS ultimo_tipo_revision,
                  ult.id AS ultimo_registro_id,
                  ult.puntaje AS ultimo_puntaje,
                  ult.fecha_registro AS ultima_fecha_registro,
                  ult.requiere_seguimiento_dece AS ultimo_requiere_dece,
                  ult.categoria_nombre AS ultima_categoria_nombre,
                  (
                    SELECT COUNT(*)
                    FROM registros_conducta rch
                    WHERE rch.alumno_id = al.id
                      AND rch.aula_id = m.aula_id
                      AND rch.fecha_registro::DATE = CURRENT_DATE
                  ) AS registros_hoy
                FROM matriculas m
                INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
                LEFT JOIN seguimientos_dece sd
                  ON sd.alumno_id = al.id
                  AND sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
                LEFT JOIN LATERAL (
                  SELECT rc.id, rc.puntaje, rc.fecha_registro, rc.requiere_seguimiento_dece,
                         cc.nombre AS categoria_nombre
                  FROM registros_conducta rc
                  INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
                  WHERE rc.alumno_id = al.id AND rc.aula_id = m.aula_id
                  ORDER BY rc.fecha_registro DESC, rc.id DESC
                  LIMIT 1
                ) ult ON TRUE
                WHERE m.aula_id = %s
                  AND m.estado = 'ACTIVA'
                  AND (
                    sd.id IS NOT NULL
                    OR COALESCE(ult.puntaje, 5) <= 2
                    OR COALESCE(ult.requiere_seguimiento_dece, FALSE) = TRUE
                  )
                ORDER BY
                  CASE
                    WHEN sd.estado = 'PENDIENTE_REVISION' THEN 1
                    WHEN sd.estado = 'EN_ACOMPANAMIENTO' THEN 2
                    ELSE 5
                  END,
                  ult.fecha_registro DESC NULLS LAST,
                  al.apellidos ASC,
                  al.nombres ASC
            """
            diario_sql = """
                SELECT
                  COUNT(*) AS total_alumnos,
                  0 AS estado_mantenido_hoy,
                  0 AS estado_actualizado_hoy,
                  COUNT(*) FILTER (
                    WHERE EXISTS (
                      SELECT 1 FROM registros_conducta rc
                      WHERE rc.alumno_id = al.id
                        AND rc.aula_id = m.aula_id
                        AND rc.fecha_registro::DATE = CURRENT_DATE
                    )
                  ) AS con_nuevas_observaciones_hoy,
                  COUNT(*) FILTER (
                    WHERE NOT EXISTS (
                      SELECT 1 FROM registros_conducta rc
                      WHERE rc.alumno_id = al.id
                        AND rc.aula_id = m.aula_id
                        AND rc.fecha_registro::DATE = CURRENT_DATE
                    )
                  ) AS pendientes_revision_hoy
                FROM matriculas m
                INNER JOIN alumnos al ON al.id = m.alumno_id AND al.activo = TRUE
                WHERE m.aula_id = %s AND m.estado = 'ACTIVA'
            """

        ac_cur = await conn.execute(acompanamiento_sql, (aula_id,))
        acompanamiento = await ac_cur.fetchall()
        d_cur = await conn.execute(diario_sql, (aula_id,))
        diario = await d_cur.fetchone() or {}

    return {
        "acompanamiento": acompanamiento,
        "migracionPendiente": not caps["has_estados_table"],
        "seguimientoDiario": {
            "totalAlumnos": int(diario.get("total_alumnos") or 0),
            "pendientesRevisionHoy": int(diario.get("pendientes_revision_hoy") or 0),
            "conNuevasObservacionesHoy": int(diario.get("con_nuevas_observaciones_hoy") or 0),
            "estadoMantenidoHoy": int(diario.get("estado_mantenido_hoy") or 0),
            "estadoActualizadoHoy": int(diario.get("estado_actualizado_hoy") or 0),
        },
    }


async def get_historial_alumno(
    alumno_id: int,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id: int | None = None,
    aula_id: int | None = None,
    page: int = 1,
    page_size: int = 4,
) -> dict[str, Any]:
    params: list[Any] = [alumno_id]
    where_clauses = ["rc.alumno_id = %s"]

    if aula_id:
        params.append(aula_id)
        where_clauses.append("rc.aula_id = %s")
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
    async with get_connection() as conn:
        caps = await _detect_conducta_capabilities(conn)
        sesion_expr = (
            "rc.sesion_evaluacion_id::text" if caps["has_sesion_col"] else "NULL::text"
        )
        items_sql = f"""
            SELECT rc.id, rc.aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
                   au.curso AS aula_curso, au.paralelo AS aula_paralelo,
                   rc.puntaje, rc.observacion, rc.requiere_seguimiento_dece, rc.fecha_registro,
                   {sesion_expr} AS sesion_evaluacion_id,
                   cc.id AS categoria_id, cc.nombre AS categoria_nombre,
                   CONCAT(u.nombres, ' ', u.apellidos) AS docente_nombre
            FROM registros_conducta rc
            INNER JOIN aulas au ON au.id = rc.aula_id
            INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
            INNER JOIN docentes d ON d.id = rc.docente_id
            INNER JOIN usuarios u ON u.id = d.usuario_id
            WHERE {where_sql}
            ORDER BY rc.fecha_registro DESC, rc.id DESC
            LIMIT %s OFFSET %s
        """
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
    docente_id: int,
    es_administrador: bool = False,
    alumno_id: int | None = None,
    search: str = "",
    estado: str = "",
    page: int | None = None,
    page_size: int = 12,
) -> dict[str, Any]:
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

    if search.strip():
        like = f"%{search.strip()}%"
        params.extend([like, like, like, like, like, like, like, like])
        where_clauses.append(
            "(ci.codigo ILIKE %s "
            "OR CONCAT(al.nombres, ' ', al.apellidos) ILIKE %s "
            "OR al.nombres ILIKE %s "
            "OR al.apellidos ILIKE %s "
            "OR COALESCE(al.cedula, '') ILIKE %s "
            "OR COALESCE(au.nombre, '') ILIKE %s "
            "OR COALESCE(au.curso, '') ILIKE %s "
            "OR COALESCE(au.paralelo, '') ILIKE %s)"
        )

    if estado.strip():
        params.append(estado.strip().upper())
        where_clauses.append("ci.estado::text = %s")

    where_sql = " AND ".join(where_clauses)
    base_from = """
        FROM codigos_invitacion ci
        INNER JOIN alumnos al ON al.id = ci.alumno_id
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id
        INNER JOIN docentes d ON d.id = ci.generado_por_docente_id
        INNER JOIN usuarios u ON u.id = d.usuario_id
    """
    count_sql = f"SELECT COUNT(*) AS total {base_from} WHERE {where_sql}"

    limit_sql = ""
    items_params = list(params)
    if page is not None:
        offset = (page - 1) * page_size
        limit_sql = "LIMIT %s OFFSET %s"
        items_params.extend([page_size, offset])

    sql = f"""
        SELECT ci.id, ci.codigo, ci.alumno_id, ci.estado, ci.fecha_expiracion,
               ci.fecha_uso, ci.created_at,
               CONCAT(al.nombres, ' ', al.apellidos) AS alumno_nombre,
               al.cedula AS alumno_cedula,
               au.nombre AS aula_nombre,
               au.curso AS aula_curso,
               au.paralelo AS aula_paralelo,
               CONCAT(u.nombres, ' ', u.apellidos) AS generado_por
        {base_from}
        WHERE {where_sql}
        ORDER BY ci.created_at DESC, ci.id DESC
        {limit_sql}
    """
    async with transaction() as conn:
        await conn.execute("SELECT fn_expirar_codigos_vencidos()")
        cnt_cur = await conn.execute(count_sql, tuple(params))
        total = int((await cnt_cur.fetchone() or {}).get("total") or 0)
        cur = await conn.execute(sql, tuple(items_params))
        items = await cur.fetchall()
    return {"total": total, "items": items}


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
        SELECT a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo,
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
        GROUP BY a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo
        ORDER BY a.nivel ASC, a.curso ASC NULLS LAST, a.paralelo ASC NULLS LAST, a.nombre ASC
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

