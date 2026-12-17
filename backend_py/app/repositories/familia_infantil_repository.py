from datetime import date
from typing import Any

from app.core.database import get_connection, transaction


async def is_alumno_vinculado_a_representante(representante_id: int, alumno_id: int) -> bool:
    sql = """
        SELECT vf.id
        FROM vinculaciones_familiares vf
        INNER JOIN alumnos al ON al.id = vf.alumno_id
        WHERE vf.representante_id = %s
          AND vf.alumno_id = %s
          AND vf.activa = TRUE
          AND al.activo = TRUE
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (representante_id, alumno_id))
        return (await cur.fetchone()) is not None


async def list_hijos_vinculados(representante_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT al.id, al.nombres, al.apellidos, al.cedula, al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo, al.nivel_explorador, al.puntos_aventura,
               vf.parentesco, vf.fecha_vinculacion,
               au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
               au.curso AS aula_curso, au.paralelo AS aula_paralelo
        FROM vinculaciones_familiares vf
        INNER JOIN alumnos al ON al.id = vf.alumno_id AND al.activo = TRUE
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        WHERE vf.representante_id = %s AND vf.activa = TRUE
        ORDER BY al.nombres ASC, al.apellidos ASC
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (representante_id,))
        return await cur.fetchall()


async def validate_code_for_family(codigo: str) -> dict[str, Any] | None:
    async with transaction() as conn:
        await conn.execute("SELECT fn_expirar_codigos_vencidos()")
        cur = await conn.execute(
            """
            SELECT ci.id, ci.codigo, ci.alumno_id, ci.estado, ci.fecha_expiracion,
                   al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos
            FROM codigos_invitacion ci
            INNER JOIN alumnos al ON al.id = ci.alumno_id
            WHERE ci.codigo = %s
            LIMIT 1
            """,
            (codigo,),
        )
        return await cur.fetchone()


async def redeem_code_via_sp(
    representante_id: int, codigo: str, parentesco: str
) -> tuple[int, int]:
    sql = """
        CALL sp_vincular_representante_por_codigo(
            %s::BIGINT,
            %s::CHAR(8),
            %s::VARCHAR,
            NULL::BIGINT,
            NULL::BIGINT
        )
    """
    async with transaction() as conn:
        cur = await conn.execute(sql, (representante_id, codigo, parentesco))
        row = await cur.fetchone()
        return int(row["out_alumno_id"]), int(row["out_vinculacion_id"])


async def register_representante_and_link(
    correo: str,
    password_hash: str,
    nombres: str,
    apellidos: str,
    telefono_contacto: str | None,
    codigo: str,
    parentesco: str,
) -> dict[str, int]:
    async with transaction() as conn:
        role_cur = await conn.execute(
            "SELECT id FROM roles WHERE codigo = 'REPRESENTANTE' LIMIT 1"
        )
        role_row = await role_cur.fetchone()
        if not role_row:
            raise RuntimeError("El rol REPRESENTANTE no existe en el catálogo.")

        user_cur = await conn.execute(
            """
            INSERT INTO usuarios (rol_id, correo, password_hash, nombres, apellidos, activo)
            VALUES (%s, %s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (role_row["id"], correo, password_hash, nombres, apellidos),
        )
        usuario_id = int((await user_cur.fetchone())["id"])

        rep_cur = await conn.execute(
            """
            INSERT INTO representantes (usuario_id, telefono_contacto, activo)
            VALUES (%s, %s, TRUE)
            RETURNING id
            """,
            (usuario_id, telefono_contacto or None),
        )
        representante_id = int((await rep_cur.fetchone())["id"])

        sp_cur = await conn.execute(
            """
            CALL sp_vincular_representante_por_codigo(
                %s::BIGINT,
                %s::CHAR(8),
                %s::VARCHAR,
                NULL::BIGINT,
                NULL::BIGINT
            )
            """,
            (representante_id, codigo, parentesco),
        )
        sp_row = await sp_cur.fetchone()
        return {
            "usuario_id": usuario_id,
            "representante_id": representante_id,
            "alumno_id": int(sp_row["out_alumno_id"]),
            "vinculacion_id": int(sp_row["out_vinculacion_id"]),
        }


async def list_categorias_activas() -> list[dict[str, Any]]:
    sql = "SELECT id, nombre, descripcion FROM categorias_conducta WHERE activa = TRUE ORDER BY id ASC"
    async with get_connection() as conn:
        cur = await conn.execute(sql)
        return await cur.fetchall()


async def get_resumen_alumno_familiar(
    alumno_id: int, mes: str | None = None
) -> dict[str, Any]:
    # IMPORTANTE: nunca consulta ni expone observaciones_dece ni flags internos de seguimiento DECE
    alumno_sql = """
        SELECT al.id, al.nombres, al.apellidos, al.cedula, al.fecha_nacimiento,
               fn_calcular_edad_alumno(al.fecha_nacimiento) AS edad,
               al.avatar_codigo, al.nivel_explorador, al.puntos_aventura,
               au.nombre AS aula_nombre, au.nivel AS aula_nivel,
               au.curso AS aula_curso, au.paralelo AS aula_paralelo,
               (
                 SELECT CONCAT(u.nombres, ' ', u.apellidos)
                 FROM asignaciones_docente ad
                 INNER JOIN docentes d ON d.id = ad.docente_id AND d.activo = TRUE
                 INNER JOIN usuarios u ON u.id = d.usuario_id AND u.activo = TRUE
                 WHERE ad.aula_id = au.id AND ad.activo = TRUE
                 ORDER BY ad.es_titular DESC, ad.id ASC
                 LIMIT 1
               ) AS docente_nombre
        FROM alumnos al
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        WHERE al.id = %s AND al.activo = TRUE
        LIMIT 1
    """
    kpis_sql = """
        SELECT
          AVG(rc.puntaje) AS promedio_periodo,
          COUNT(*) AS observaciones_compartidas,
          COUNT(DISTINCT rc.categoria_id) AS categorias_trabajadas
        FROM registros_conducta rc
        WHERE rc.alumno_id = %s
    """
    fortaleza_sql = """
        SELECT cc.nombre AS categoria_nombre, ROUND(AVG(rc.puntaje), 1) AS promedio
        FROM registros_conducta rc
        INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
        WHERE rc.alumno_id = %s
        GROUP BY cc.id, cc.nombre
        ORDER BY AVG(rc.puntaje) DESC, COUNT(*) DESC
        LIMIT 1
    """
    meses_sql = """
        SELECT DISTINCT TO_CHAR(rc.fecha_registro, 'YYYY-MM') AS mes
        FROM registros_conducta rc
        WHERE rc.alumno_id = %s
        ORDER BY mes DESC
    """
    ultimos_params: list[Any] = [alumno_id]
    mes_clause = ""
    if mes:
        mes_clause = " AND TO_CHAR(rc.fecha_registro, 'YYYY-MM') = %s"
        ultimos_params.append(mes)
    ultimos_sql = f"""
        SELECT rc.id, rc.puntaje, rc.observacion, rc.fecha_registro,
               cc.nombre AS categoria_nombre
        FROM registros_conducta rc
        INNER JOIN categorias_conducta cc ON cc.id = rc.categoria_id
        WHERE rc.alumno_id = %s{mes_clause}
        ORDER BY rc.fecha_registro DESC, rc.id DESC
        LIMIT 6
    """
    habitos_sql = """
        SELECT id, categoria_id, titulo, descripcion, pasos_json, puntos_recompensa
        FROM actividades_educativas
        WHERE tipo = 'HABITO_CASA' AND activa = TRUE
        ORDER BY id ASC
        LIMIT 4
    """
    async with get_connection() as conn:
        al_cur = await conn.execute(alumno_sql, (alumno_id,))
        alumno = await al_cur.fetchone()
        kpi_cur = await conn.execute(kpis_sql, (alumno_id,))
        kpi_row = await kpi_cur.fetchone() or {}
        fort_cur = await conn.execute(fortaleza_sql, (alumno_id,))
        fort_row = await fort_cur.fetchone()
        meses_cur = await conn.execute(meses_sql, (alumno_id,))
        meses = [r["mes"] for r in await meses_cur.fetchall()]
        ult_cur = await conn.execute(ultimos_sql, tuple(ultimos_params))
        ultimos = await ult_cur.fetchall()
        hab_cur = await conn.execute(habitos_sql)
        habitos = await hab_cur.fetchall()

    avg_raw = kpi_row.get("promedio_periodo")
    fortaleza = (
        f"Fortaleza destacada: {fort_row['categoria_nombre']} "
        f"(promedio {float(fort_row['promedio']):.1f} / 5)."
        if fort_row
        else None
    )
    return {
        "alumno": alumno,
        "kpis": {
            "promedioPeriodo": round(float(avg_raw), 1) if avg_raw is not None else 0,
            "observacionesCompartidas": int(kpi_row.get("observaciones_compartidas") or 0),
            "categoriasTrabajadas": int(kpi_row.get("categorias_trabajadas") or 0),
        },
        "fortaleza": fortaleza,
        "mesesDisponibles": meses,
        "avancesRecientes": ultimos,
        "ultimaBuenaNoticia": ultimos[0] if ultimos else None,
        "habitosCasa": habitos,
    }


async def get_historial_familiar(
    alumno_id: int,
    fecha_inicio: str | None = None,
    fecha_fin: str | None = None,
    categoria_id: int | None = None,
    page: int = 1,
    page_size: int = 6,
) -> dict[str, Any]:
    # Excluye explícitamente requiere_seguimiento_dece, seguimientos_dece y observaciones_dece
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
        SELECT COUNT(*) AS registros_totales,
               AVG(rc.puntaje) AS promedio_periodo,
               COUNT(DISTINCT rc.categoria_id) AS categorias_trabajadas
        FROM registros_conducta rc
        WHERE {where_sql}
    """
    items_sql = f"""
        SELECT rc.id, rc.puntaje, rc.observacion, rc.fecha_registro,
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
            "categoriasTrabajadas": int(stats.get("categorias_trabajadas") or 0),
        },
        "items": items,
    }


async def get_reporte_familiar_completo(alumno_id: int) -> dict[str, Any]:
    resumen = await get_resumen_alumno_familiar(alumno_id)
    historial = await get_historial_familiar(alumno_id, page=1, page_size=200)
    return {
        "alumno": resumen["alumno"],
        "kpis": resumen["kpis"],
        "fortaleza": resumen["fortaleza"],
        "registros": historial["items"],
    }


async def get_aventura_infantil(alumno_id: int) -> dict[str, Any]:
    alumno_sql = """
        SELECT al.id, al.nombres, al.apellidos, al.avatar_codigo,
               al.nivel_explorador, al.puntos_aventura,
               au.nombre AS aula_nombre, au.curso AS aula_curso, au.paralelo AS aula_paralelo
        FROM alumnos al
        LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
        LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
        WHERE al.id = %s AND al.activo = TRUE
        LIMIT 1
    """
    misiones_sql = """
        SELECT ae.id, ae.titulo, ae.descripcion, ae.pasos_json, ae.puntos_recompensa,
               cc.nombre AS categoria_nombre,
               pa.estado AS progreso_estado, pa.fecha_completado
        FROM actividades_educativas ae
        LEFT JOIN categorias_conducta cc ON cc.id = ae.categoria_id
        LEFT JOIN progreso_actividades_alumno pa
          ON pa.actividad_id = ae.id AND pa.alumno_id = %s
        WHERE ae.tipo = 'MISION_INFANTIL' AND ae.activa = TRUE
        ORDER BY ae.id ASC
    """
    insignias_sql = """
        SELECT i.id, i.codigo, i.nombre, i.descripcion, i.icono, i.color_tema,
               ia.fecha_obtencion
        FROM insignias_alumno ia
        INNER JOIN insignias i ON i.id = ia.insignia_id
        WHERE ia.alumno_id = %s
        ORDER BY ia.fecha_obtencion DESC
    """
    juegos_sql = """
        SELECT id, codigo, nombre, habilidad, total_parejas
        FROM juegos
        WHERE activo = TRUE
        ORDER BY id ASC
    """
    async with get_connection() as conn:
        al_cur = await conn.execute(alumno_sql, (alumno_id,))
        alumno = await al_cur.fetchone()
        mis_cur = await conn.execute(misiones_sql, (alumno_id,))
        misiones = await mis_cur.fetchall()
        ins_cur = await conn.execute(insignias_sql, (alumno_id,))
        insignias = await ins_cur.fetchall()
        jue_cur = await conn.execute(juegos_sql)
        juegos = await jue_cur.fetchall()

    return {
        "alumno": alumno,
        "misiones": misiones,
        "insignias": insignias,
        "juegos": juegos,
    }


async def update_avatar_alumno(alumno_id: int, avatar_codigo: str) -> dict[str, Any] | None:
    sql = """
        UPDATE alumnos
        SET avatar_codigo = %s
        WHERE id = %s AND activo = TRUE
        RETURNING id, nombres, apellidos, avatar_codigo, nivel_explorador, puntos_aventura
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (avatar_codigo, alumno_id))
        return await cur.fetchone()


async def iniciar_mision_infantil(alumno_id: int, actividad_id: int) -> dict[str, Any] | None:
    async with transaction() as conn:
        act_cur = await conn.execute(
            """
            SELECT id, titulo
            FROM actividades_educativas
            WHERE id = %s AND tipo = 'MISION_INFANTIL' AND activa = TRUE
            LIMIT 1
            """,
            (actividad_id,),
        )
        actividad = await act_cur.fetchone()
        if not actividad:
            return None

        prog_cur = await conn.execute(
            """
            SELECT id, estado, fecha_asignacion, fecha_completado
            FROM progreso_actividades_alumno
            WHERE alumno_id = %s AND actividad_id = %s
            LIMIT 1
            """,
            (alumno_id, actividad_id),
        )
        prog = await prog_cur.fetchone()
        if prog:
            return {
                "progresoId": prog["id"],
                "estado": prog["estado"],
                "fechaAsignacion": prog["fecha_asignacion"],
                "fechaCompletado": prog["fecha_completado"],
            }

        ins_cur = await conn.execute(
            """
            INSERT INTO progreso_actividades_alumno
              (alumno_id, actividad_id, estado, fecha_asignacion)
            VALUES (%s, %s, 'EN_PROGRESO', %s)
            RETURNING id, estado, fecha_asignacion, fecha_completado
            """,
            (alumno_id, actividad_id, date.today()),
        )
        row = await ins_cur.fetchone()
        return {
            "progresoId": row["id"],
            "estado": row["estado"],
            "fechaAsignacion": row["fecha_asignacion"],
            "fechaCompletado": row["fecha_completado"],
        }


async def completar_mision_infantil(alumno_id: int, actividad_id: int) -> dict[str, Any] | None:
    async with transaction() as conn:
        act_cur = await conn.execute(
            """
            SELECT id, titulo, puntos_recompensa
            FROM actividades_educativas
            WHERE id = %s AND tipo = 'MISION_INFANTIL' AND activa = TRUE
            LIMIT 1
            """,
            (actividad_id,),
        )
        actividad = await act_cur.fetchone()
        if not actividad:
            return None

        prog_cur = await conn.execute(
            """
            SELECT id, estado
            FROM progreso_actividades_alumno
            WHERE alumno_id = %s AND actividad_id = %s
            LIMIT 1
            """,
            (alumno_id, actividad_id),
        )
        prog = await prog_cur.fetchone()
        ya_completada = bool(prog and prog["estado"] == "COMPLETADA")

        if prog:
            prog_upd = await conn.execute(
                """
                UPDATE progreso_actividades_alumno
                SET estado = 'COMPLETADA'
                WHERE id = %s
                RETURNING id, estado, fecha_completado
                """,
                (prog["id"],),
            )
            prog_row = await prog_upd.fetchone()
        else:
            prog_ins = await conn.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'COMPLETADA', %s)
                RETURNING id, estado, fecha_completado
                """,
                (alumno_id, actividad_id, date.today()),
            )
            prog_row = await prog_ins.fetchone()

        puntos_ganados = 0 if ya_completada else int(actividad["puntos_recompensa"])
        al_cur = await conn.execute(
            """
            UPDATE alumnos
            SET puntos_aventura = puntos_aventura + %s,
                nivel_explorador = GREATEST(1, 1 + ((puntos_aventura + %s) / 50))
            WHERE id = %s
            RETURNING puntos_aventura, nivel_explorador
            """,
            (puntos_ganados, puntos_ganados, alumno_id),
        )
        al_row = await al_cur.fetchone()

        ins_cur = await conn.execute(
            """
            SELECT i.codigo, i.nombre, ia.fecha_obtencion
            FROM insignias_alumno ia
            INNER JOIN insignias i ON i.id = ia.insignia_id
            WHERE ia.alumno_id = %s
            ORDER BY ia.fecha_obtencion DESC
            """,
            (alumno_id,),
        )
        insignias = await ins_cur.fetchall()

    return {
        "progresoId": prog_row["id"],
        "estado": prog_row["estado"],
        "fechaCompletado": prog_row["fecha_completado"],
        "puntosOtorgados": puntos_ganados,
        "puntosAventura": al_row["puntos_aventura"],
        "nivelExplorador": al_row["nivel_explorador"],
        "insignias": insignias,
    }


async def list_resultados_juegos(alumno_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT rj.id, j.codigo AS juego_codigo, j.nombre AS juego_nombre,
               rj.parejas_encontradas, rj.intentos_totales, rj.estrellas,
               rj.completado, rj.puntos_otorgados, rj.fecha_partida
        FROM resultados_juegos rj
        INNER JOIN juegos j ON j.id = rj.juego_id
        WHERE rj.alumno_id = %s
        ORDER BY rj.fecha_partida DESC, rj.id DESC
        LIMIT 20
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (alumno_id,))
        return await cur.fetchall()


async def save_resultado_juego(
    alumno_id: int,
    juego_codigo: str,
    parejas_encontradas: int,
    intentos_totales: int,
    estrellas: int,
    completado: bool,
    puntos_otorgados: int,
) -> dict[str, Any] | None:
    async with transaction() as conn:
        j_cur = await conn.execute(
            "SELECT id, codigo, nombre FROM juegos WHERE codigo = %s AND activo = TRUE LIMIT 1",
            (juego_codigo,),
        )
        juego = await j_cur.fetchone()
        if not juego:
            return None

        res_cur = await conn.execute(
            """
            INSERT INTO resultados_juegos
              (alumno_id, juego_id, parejas_encontradas, intentos_totales,
               estrellas, completado, puntos_otorgados)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, fecha_partida
            """,
            (
                alumno_id,
                juego["id"],
                parejas_encontradas,
                intentos_totales,
                estrellas,
                completado,
                puntos_otorgados,
            ),
        )
        res_row = await res_cur.fetchone()

        al_cur = await conn.execute(
            """
            UPDATE alumnos
            SET puntos_aventura = puntos_aventura + %s,
                nivel_explorador = GREATEST(1, 1 + ((puntos_aventura + %s) / 50))
            WHERE id = %s
            RETURNING puntos_aventura, nivel_explorador
            """,
            (puntos_otorgados, puntos_otorgados, alumno_id),
        )
        al_row = await al_cur.fetchone()

        ins_cur = await conn.execute(
            """
            SELECT i.codigo, i.nombre, ia.fecha_obtencion
            FROM insignias_alumno ia
            INNER JOIN insignias i ON i.id = ia.insignia_id
            WHERE ia.alumno_id = %s
            ORDER BY ia.fecha_obtencion DESC
            """,
            (alumno_id,),
        )
        insignias = await ins_cur.fetchall()

    return {
        "id": res_row["id"],
        "juegoCodigo": juego["codigo"],
        "estrellas": estrellas,
        "puntosOtorgados": puntos_otorgados,
        "puntosAventura": al_row["puntos_aventura"],
        "nivelExplorador": al_row["nivel_explorador"],
        "fechaPartida": res_row["fecha_partida"],
        "insignias": insignias,
    }
