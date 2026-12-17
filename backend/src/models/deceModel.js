const { getPool } = require('../config/database');

async function getKpis() {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT
       COUNT(CASE WHEN sd.estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO') THEN 1 END) AS casos_activos,
       COUNT(CASE WHEN sd.estado = 'PENDIENTE_REVISION' THEN 1 END) AS pendiente_revision,
       COUNT(CASE WHEN sd.estado = 'EN_ACOMPANAMIENTO' THEN 1 END) AS en_acompanamiento
     FROM seguimientos_dece sd
     INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE`
  );

  const row = rows[0] || {};
  return {
    casosActivos: Number(row.casos_activos || 0),
    pendienteRevision: Number(row.pendiente_revision || 0),
    enAcompanamiento: Number(row.en_acompanamiento || 0)
  };
}

async function listAulasActivas() {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT id, nombre, nivel, periodo_lectivo
     FROM aulas
     WHERE activa = TRUE
     ORDER BY nombre ASC`
  );
  return rows;
}

async function listCasos({ aulaId = null, estado = null } = {}) {
  const pool = getPool();
  const whereClauses = ['al.activo = TRUE'];
  const params = [];

  if (aulaId) {
    params.push(aulaId);
    whereClauses.push(`au.id = $${params.length}`);
  }

  if (estado) {
    params.push(estado);
    whereClauses.push(`sd.estado = $${params.length}`);
  }

  const { rows } = await pool.query(
    `SELECT sd.id, sd.alumno_id, sd.ultimo_registro_id, sd.estado,
            sd.fecha_apertura, sd.fecha_actualizacion,
            al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
            al.avatar_codigo,
            au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
            rc.fecha_registro AS ultimo_registro_fecha,
            rc.puntaje AS ultimo_registro_puntaje,
            cc.nombre AS ultima_categoria,
            (SELECT COUNT(*)
             FROM registros_conducta rc2
             WHERE rc2.alumno_id = sd.alumno_id AND rc2.requiere_seguimiento_dece = TRUE) AS total_registros_marcados
     FROM seguimientos_dece sd
     INNER JOIN alumnos al ON al.id = sd.alumno_id
     LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
     LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
     LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
     LEFT JOIN categorias_conducta cc ON cc.id = rc.categoria_id
     WHERE ${whereClauses.join(' AND ')}
     ORDER BY CASE sd.estado
                WHEN 'PENDIENTE_REVISION' THEN 1
                WHEN 'EN_ACOMPANAMIENTO' THEN 2
                WHEN 'CERRADO' THEN 3
                ELSE 4
              END,
              sd.fecha_actualizacion DESC, sd.id DESC`,
    params
  );

  return rows;
}

async function findCasoById(seguimientoId) {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT sd.id, sd.alumno_id, sd.ultimo_registro_id, sd.estado,
            sd.fecha_apertura, sd.fecha_actualizacion,
            al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
            EXTRACT(YEAR FROM AGE(CURRENT_DATE, al.fecha_nacimiento))::INT AS alumno_edad,
            al.avatar_codigo,
            au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel,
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
     WHERE sd.id = $1
     LIMIT 1`,
    [seguimientoId]
  );

  return rows[0] || null;
}

async function listObservacionesBySeguimiento(seguimientoId) {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT od.id, od.seguimiento_id, od.nota_interna, od.proximo_paso, od.fecha_observacion,
            pd.cargo,
            CONCAT(u.nombres, ' ', u.apellidos) AS autor_nombre
     FROM observaciones_dece od
     INNER JOIN personal_dece pd ON pd.id = od.personal_dece_id
     INNER JOIN usuarios u ON u.id = pd.usuario_id
     WHERE od.seguimiento_id = $1
     ORDER BY od.fecha_observacion DESC, od.id DESC`,
    [seguimientoId]
  );
  return rows;
}

async function findPersonalDeceByUsuarioId(usuarioId) {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT id, cargo, activo
     FROM personal_dece
     WHERE usuario_id = $1 AND activo = TRUE
     LIMIT 1`,
    [usuarioId]
  );
  return rows[0] || null;
}

async function updateEstadoCaso(seguimientoId, nuevoEstado) {
  const pool = getPool();
  const res = await pool.query(
    'UPDATE seguimientos_dece SET estado = $1 WHERE id = $2',
    [nuevoEstado, seguimientoId]
  );
  return res.rowCount > 0;
}

async function createObservacion({ seguimientoId, personalDeceId, notaInterna, proximoPaso = null }) {
  const pool = getPool();
  const res = await pool.query(
    `INSERT INTO observaciones_dece (seguimiento_id, personal_dece_id, nota_interna, proximo_paso)
     VALUES ($1, $2, $3, $4)
     RETURNING id`,
    [seguimientoId, personalDeceId, notaInterna, proximoPaso || null]
  );
  return res.rows[0].id;
}

async function getConsolidadoPorAula(periodoLectivo = null) {
  const pool = getPool();
  const { rows } = await pool.query('SELECT * FROM fn_consolidado_dece_por_aula($1)', [
    periodoLectivo || null
  ]);
  return rows.map((row) => ({
    ...row,
    promedio_puntaje: row.promedio_puntaje !== null ? Number(row.promedio_puntaje) : null
  }));
}

async function listPersonalDeceActivo() {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT pd.id, pd.cargo,
            CONCAT(u.nombres, ' ', u.apellidos) AS nombre_completo
     FROM personal_dece pd
     INNER JOIN usuarios u ON u.id = pd.usuario_id
     WHERE pd.activo = TRUE AND u.activo = TRUE
     ORDER BY u.apellidos ASC, u.nombres ASC`
  );
  return rows;
}

async function getObservacionesKpis() {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT
       COUNT(*) AS total_observaciones,
       COUNT(CASE WHEN NULLIF(TRIM(COALESCE(od.proximo_paso, '')), '') IS NOT NULL THEN 1 END) AS con_proximo_paso,
       COUNT(DISTINCT od.seguimiento_id) AS casos_con_observaciones,
       COUNT(CASE WHEN od.fecha_observacion >= NOW() - INTERVAL '7 days' THEN 1 END) AS ultimos_7_dias
     FROM observaciones_dece od
     INNER JOIN seguimientos_dece sd ON sd.id = od.seguimiento_id
     INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE`
  );
  const row = rows[0] || {};
  return {
    totalObservaciones: Number(row.total_observaciones || 0),
    conProximoPaso: Number(row.con_proximo_paso || 0),
    casosConObservaciones: Number(row.casos_con_observaciones || 0),
    ultimos7Dias: Number(row.ultimos_7_dias || 0)
  };
}

function buildObservacionesWhere({
  aulaId = null,
  estado = null,
  personalDeceId = null,
  search = '',
  fechaInicio = null,
  fechaFin = null,
  soloConProximoPaso = false
}) {
  const whereClauses = ['al.activo = TRUE'];
  const params = [];

  if (aulaId) {
    params.push(aulaId);
    whereClauses.push(`au.id = $${params.length}`);
  }
  if (estado) {
    params.push(estado);
    whereClauses.push(`sd.estado = $${params.length}`);
  }
  if (personalDeceId) {
    params.push(personalDeceId);
    whereClauses.push(`od.personal_dece_id = $${params.length}`);
  }
  if (fechaInicio) {
    params.push(fechaInicio);
    whereClauses.push(`od.fecha_observacion::DATE >= $${params.length}::DATE`);
  }
  if (fechaFin) {
    params.push(fechaFin);
    whereClauses.push(`od.fecha_observacion::DATE <= $${params.length}::DATE`);
  }
  if (soloConProximoPaso) {
    whereClauses.push("NULLIF(TRIM(COALESCE(od.proximo_paso, '')), '') IS NOT NULL");
  }
  if (search) {
    params.push(`%${search}%`);
    const p = `$${params.length}`;
    whereClauses.push(
      `(CONCAT(al.nombres, ' ', al.apellidos) ILIKE ${p} ` +
        `OR od.nota_interna ILIKE ${p} ` +
        `OR COALESCE(od.proximo_paso, '') ILIKE ${p} ` +
        `OR CONCAT(u.nombres, ' ', u.apellidos) ILIKE ${p})`
    );
  }

  return { whereSql: whereClauses.join(' AND '), params };
}

async function listObservacionesPanel({
  aulaId = null,
  estado = null,
  personalDeceId = null,
  search = '',
  fechaInicio = null,
  fechaFin = null,
  soloConProximoPaso = false,
  page = 1,
  pageSize = 8
} = {}) {
  const pool = getPool();
  const { whereSql, params } = buildObservacionesWhere({
    aulaId,
    estado,
    personalDeceId,
    search,
    fechaInicio,
    fechaFin,
    soloConProximoPaso
  });

  const baseFrom = `
    FROM observaciones_dece od
    INNER JOIN seguimientos_dece sd ON sd.id = od.seguimiento_id
    INNER JOIN alumnos al ON al.id = sd.alumno_id
    INNER JOIN personal_dece pd ON pd.id = od.personal_dece_id
    INNER JOIN usuarios u ON u.id = pd.usuario_id
    LEFT JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
    LEFT JOIN aulas au ON au.id = m.aula_id AND au.activa = TRUE
  `;

  const countRes = await pool.query(`SELECT COUNT(*) AS total ${baseFrom} WHERE ${whereSql}`, params);
  const total = Number(countRes.rows[0]?.total || 0);
  const offset = (page - 1) * pageSize;

  const limitIdx = params.length + 1;
  const offsetIdx = params.length + 2;
  const itemsRes = await pool.query(
    `SELECT od.id, od.seguimiento_id, od.personal_dece_id, od.nota_interna,
            od.proximo_paso, od.fecha_observacion,
            pd.cargo AS autor_cargo,
            CONCAT(u.nombres, ' ', u.apellidos) AS autor_nombre,
            sd.estado AS caso_estado,
            al.id AS alumno_id, al.nombres AS alumno_nombres, al.apellidos AS alumno_apellidos,
            al.avatar_codigo,
            au.id AS aula_id, au.nombre AS aula_nombre, au.nivel AS aula_nivel
     ${baseFrom}
     WHERE ${whereSql}
     ORDER BY od.fecha_observacion DESC, od.id DESC
     LIMIT $${limitIdx} OFFSET $${offsetIdx}`,
    [...params, pageSize, offset]
  );

  return { total, items: itemsRes.rows };
}

module.exports = {
  getKpis,
  listAulasActivas,
  listCasos,
  findCasoById,
  listObservacionesBySeguimiento,
  findPersonalDeceByUsuarioId,
  updateEstadoCaso,
  createObservacion,
  getConsolidadoPorAula,
  listPersonalDeceActivo,
  getObservacionesKpis,
  listObservacionesPanel
};
