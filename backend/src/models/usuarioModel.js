const { getPool } = require('../config/database');

async function findByEmailWithRole(correo) {
  const pool = getPool();
  const { rows } = await pool.query(
    `SELECT u.id, u.correo, u.password_hash, u.nombres, u.apellidos, u.activo,
            r.codigo AS rol,
            d.id AS docente_id, d.es_administrador, d.especialidad, d.activo AS docente_activo,
            pd.id AS personal_dece_id, pd.cargo AS dece_cargo, pd.activo AS dece_activo
     FROM usuarios u
     INNER JOIN roles r ON r.id = u.rol_id
     LEFT JOIN docentes d ON d.usuario_id = u.id
     LEFT JOIN personal_dece pd ON pd.usuario_id = u.id
     WHERE LOWER(u.correo) = LOWER($1)
     LIMIT 1`,
    [correo]
  );
  return rows[0] || null;
}

async function updateLastAccess(usuarioId) {
  const pool = getPool();
  await pool.query('UPDATE usuarios SET ultimo_acceso = NOW() WHERE id = $1', [usuarioId]);
}

module.exports = {
  findByEmailWithRole,
  updateLastAccess
};
