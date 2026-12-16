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

module.exports = {
  getKpis,
  listAulasActivas,
  listCasos,
  findCasoById,
  listObservacionesBySeguimiento,
  findPersonalDeceByUsuarioId,
  updateEstadoCaso,
  createObservacion
};
