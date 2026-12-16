/**
 * Pruebas de integración reales contra PostgreSQL 17 (localhost:5432).
 * Requiere archivo .env válido, esquema ejecutado (db:setup) y docente administrador inicializado.
 * Limpia los registros temporales creados al finalizar la ejecución.
 */
const assert = require('node:assert/strict');
const bcrypt = require('bcryptjs');
const { validateEnv } = require('../src/config/env');
const { getPool, testConnection, closePool } = require('../src/config/database');
const docenteModel = require('../src/models/docenteModel');
const aulaModel = require('../src/models/aulaModel');
const deceModel = require('../src/models/deceModel');
const adminDocenteService = require('../src/services/adminDocenteService');
const docenteService = require('../src/services/docenteService');
const deceService = require('../src/services/deceService');
const authService = require('../src/services/authService');

async function runPostgreSQLIntegration() {
  validateEnv();
  const ok = await testConnection();
  assert.equal(ok, true);
  console.log('PASS: Conexión al pool PostgreSQL en puerto configurado');

  const pool = getPool();
  const { rows: roles } = await pool.query('SELECT codigo FROM roles ORDER BY id ASC');
  assert.deepEqual(
    roles.map((r) => r.codigo),
    ['DOCENTE', 'REPRESENTANTE', 'DECE']
  );
  console.log('PASS: Catálogo de 3 roles verificado en PostgreSQL');

  const { rows: cats } = await pool.query('SELECT nombre FROM categorias_conducta WHERE activa = TRUE');
  assert.ok(cats.length >= 3);
  console.log('PASS: Catálogo de categorías de conducta verificado en PostgreSQL');

  const adminExists = await docenteModel.hasAnyAdmin();
  assert.equal(adminExists, true, 'Debe existir un docente administrador inicializado.');

  const suffix = Date.now();
  const tempEmail = `test.docente.${suffix}@edupeque.local`;
  const tempPass = `TempPass#${suffix}`;

  let createdDocente = null;
  let createdAula = null;
  let createdAlumno = null;
  let createdSeguimientoId = null;

  try {
    createdDocente = await adminDocenteService.createDocente({
      nombres: 'Prueba',
      apellidos: 'Integracion',
      correo: tempEmail,
      password: tempPass,
      especialidad: 'Inicial',
      esAdministrador: false
    });

    const logged = await authService.login({
      correo: tempEmail,
      password: tempPass,
      rolEsperado: 'DOCENTE'
    });
    assert.equal(logged.esAdministrador, false);
    const { rows: userRows } = await pool.query('SELECT password_hash FROM usuarios WHERE id = $1', [logged.id]);
    assert.equal(await bcrypt.compare(tempPass, userRows[0].password_hash), true);
    console.log('PASS: Login con bcrypt contra PostgreSQL');

    createdAula = await adminDocenteService.createAula({
      nombre: `Aula Test ${suffix}`,
      nivel: 'Inicial 2',
      periodoLectivo: '2026',
      capacidad: 15
    });

    await adminDocenteService.assignDocente({
      docenteId: createdDocente.id,
      aulaId: createdAula.id,
      esTitular: true
    });
    // Verificar upsert ON CONFLICT en asignaciones_docente
    await adminDocenteService.assignDocente({
      docenteId: createdDocente.id,
      aulaId: createdAula.id,
      esTitular: false
    });

    const adminAulas = await aulaModel.findAllForAdmin();
    const matchedAula = adminAulas.find((a) => a.id === createdAula.id);
    assert.ok(matchedAula && matchedAula.docentes_asignados.includes('Prueba Integracion'));
    console.log('PASS: Upsert ON CONFLICT y STRING_AGG en aulas verificado en PostgreSQL');

    createdAlumno = await adminDocenteService.createAlumno({
      nombres: 'Alumno',
      apellidos: `Prueba${suffix}`,
      fechaNacimiento: '2022-04-10',
      avatarCodigo: 'menta',
      aulaId: createdAula.id
    });

    // Verificar trigger BEFORE UPDATE (updated_at) en alumnos
    const { rows: beforeAlumno } = await pool.query('SELECT updated_at FROM alumnos WHERE id = $1', [createdAlumno.id]);
    await new Promise((resolve) => setTimeout(resolve, 25));
    await adminDocenteService.updateAlumno(String(createdAlumno.id), {
      nombres: 'Alumno',
      apellidos: `Prueba${suffix}`,
      fechaNacimiento: '2022-04-10',
      avatarCodigo: 'violeta'
    });
    const { rows: afterAlumno } = await pool.query('SELECT updated_at FROM alumnos WHERE id = $1', [createdAlumno.id]);
    assert.ok(new Date(afterAlumno[0].updated_at) > new Date(beforeAlumno[0].updated_at));
    console.log('PASS: Trigger BEFORE UPDATE (fn_set_updated_at) verificado en PostgreSQL');

    const normalUser = { docenteId: createdDocente.id, esAdministrador: false };
    const panel = await docenteService.getPanelData(normalUser, {
      aulaId: createdAula.id,
      search: `prueba${suffix}`
    });
    assert.equal(panel.kpis.alumnosEnAula, 1);
    assert.equal(panel.alumnos.items.length, 1);
    assert.ok(Number.isInteger(panel.alumnos.items[0].edad));
    console.log('PASS: Búsqueda insensible a mayúsculas (ILIKE) y cálculo de edad (AGE) en PostgreSQL');

    const reg = await docenteService.crearRegistroConducta(normalUser, {
      alumnoId: createdAlumno.id,
      categoriaId: 1,
      puntaje: 5,
      observacion: 'Registro de integración verificado en PostgreSQL.',
      requiereSeguimientoDece: true
    });
    assert.ok(reg.id > 0);

    const { rows: segRows } = await pool.query(
      'SELECT id, estado, fecha_actualizacion FROM seguimientos_dece WHERE alumno_id = $1',
      [createdAlumno.id]
    );
    assert.equal(segRows.length, 1);
    createdSeguimientoId = segRows[0].id;

    await new Promise((resolve) => setTimeout(resolve, 25));
    await deceService.cambiarEstadoCaso(String(createdSeguimientoId), { estado: 'EN_ACOMPANAMIENTO' });
    const casoDetalle = await deceModel.findCasoById(createdSeguimientoId);
    assert.equal(casoDetalle.estado, 'EN_ACOMPANAMIENTO');
    assert.ok(new Date(casoDetalle.fecha_actualizacion) > new Date(segRows[0].fecha_actualizacion));
    console.log('PASS: Derivación DECE y trigger fn_set_fecha_actualizacion verificados en PostgreSQL');

    const hist = await docenteService.getHistorialAlumno(normalUser, String(createdAlumno.id), {});
    assert.equal(hist.kpis.registrosTotales, 1);

    const code = await docenteService.generarCodigoVinculacion(normalUser, {
      alumnoId: createdAlumno.id,
      diasVigencia: 7
    });
    const validated = await docenteService.validarCodigoVinculacion(code.codigo);
    assert.equal(validated.valido, true);
    console.log('PASS: Flujo completo docente (aulas, asignaciones, alumnos, conducta, DECE, códigos) en PostgreSQL');
  } finally {
    if (createdSeguimientoId) {
      await pool.query('DELETE FROM observaciones_dece WHERE seguimiento_id = $1', [createdSeguimientoId]);
      await pool.query('DELETE FROM seguimientos_dece WHERE id = $1', [createdSeguimientoId]);
    }
    if (createdAlumno) {
      await pool.query('DELETE FROM codigos_invitacion WHERE alumno_id = $1', [createdAlumno.id]);
      await pool.query('DELETE FROM registros_conducta WHERE alumno_id = $1', [createdAlumno.id]);
      await pool.query('DELETE FROM matriculas WHERE alumno_id = $1', [createdAlumno.id]);
      await pool.query('DELETE FROM alumnos WHERE id = $1', [createdAlumno.id]);
    }
    if (createdDocente && createdAula) {
      await pool.query('DELETE FROM asignaciones_docente WHERE docente_id = $1 AND aula_id = $2', [
        createdDocente.id,
        createdAula.id
      ]);
    }
    if (createdAula) {
      await pool.query('DELETE FROM aulas WHERE id = $1', [createdAula.id]);
    }
    if (createdDocente) {
      const uid = createdDocente.usuario_id;
      await pool.query('DELETE FROM docentes WHERE id = $1', [createdDocente.id]);
      await pool.query('DELETE FROM usuarios WHERE id = $1', [uid]);
    }
    await closePool();
  }
}

runPostgreSQLIntegration().catch((error) => {
  console.error('Error en integración PostgreSQL:', error.message);
  process.exit(1);
});
