const assert = require('node:assert/strict');
const express = require('express');
const session = require('express-session');

const database = require('../src/config/database');
const deceModel = require('../src/models/deceModel');
const deceService = require('../src/services/deceService');
const deceRoutes = require('../src/routes/deceRoutes');
const { errorHandler } = require('../src/middleware/errorHandler');

async function runDeceTests() {
  const results = [];

  async function test(name, fn) {
    try {
      await fn();
      results.push({ name, ok: true });
      console.log(`PASS: ${name}`);
    } catch (error) {
      results.push({ name, ok: false, error });
      console.error(`FAIL: ${name} -> ${error.message}`);
      throw error;
    }
  }

  // 1. Consulta de panel DECE y validación de filtros
  await test('Panel DECE y validación de filtros de aula y estado', async () => {
    const originalKpis = deceModel.getKpis;
    const originalAulas = deceModel.listAulasActivas;
    const originalCasos = deceModel.listCasos;

    deceModel.getKpis = async () => ({
      casosActivos: 2,
      pendienteRevision: 1,
      enAcompanamiento: 1
    });
    deceModel.listAulasActivas = async () => [
      { id: 1, nombre: 'Aula Girasoles', nivel: 'Inicial 2', periodo_lectivo: '2026' }
    ];
    deceModel.listCasos = async () => [
      { id: 10, alumno_nombres: 'Mateo', alumno_apellidos: 'Mendoza', estado: 'PENDIENTE_REVISION' }
    ];

    try {
      const panel = await deceService.getPanelSeguimiento({ estado: 'PENDIENTE_REVISION' });
      assert.equal(panel.kpis.casosActivos, 2);
      assert.equal(panel.casos.length, 1);

      await assert.rejects(
        () => deceService.getPanelSeguimiento({ aulaId: 'abc' }),
        { statusCode: 400 }
      );

      await assert.rejects(
        () => deceService.getPanelSeguimiento({ estado: 'ESTADO_INVALIDO' }),
        { statusCode: 400 }
      );
    } finally {
      deceModel.getKpis = originalKpis;
      deceModel.listAulasActivas = originalAulas;
      deceModel.listCasos = originalCasos;
    }
  });

  // 2. Cambio de estado y registro de observación interna confidencial
  await test('Cambio de estado y registro de observación interna DECE', async () => {
    const originalFindCaso = deceModel.findCasoById;
    const originalUpdateEstado = deceModel.updateEstadoCaso;
    const originalFindPersonal = deceModel.findPersonalDeceByUsuarioId;
    const originalCreateObs = deceModel.createObservacion;

    deceModel.findCasoById = async (id) => (id === 10 ? { id: 10, estado: 'PENDIENTE_REVISION' } : null);
    deceModel.updateEstadoCaso = async (id) => id === 10;
    deceModel.findPersonalDeceByUsuarioId = async () => ({ id: 4, cargo: 'Orientación', activo: 1 });
    deceModel.createObservacion = async () => 55;

    try {
      const updated = await deceService.cambiarEstadoCaso('10', { estado: 'EN_ACOMPANAMIENTO' });
      assert.equal(updated.estado, 'EN_ACOMPANAMIENTO');

      await assert.rejects(
        () => deceService.cambiarEstadoCaso('10', { estado: 'OTRO' }),
        { statusCode: 400 }
      );

      await assert.rejects(
        () => deceService.agregarObservacion({ id: 30 }, '10', { notaInterna: 'Ok' }),
        { statusCode: 400 }
      );

      const obs = await deceService.agregarObservacion({ id: 30 }, '10', {
        notaInterna: 'Se coordina entrevista inicial con el equipo docente.',
        proximoPaso: 'Reunión de seguimiento el viernes.'
      });
      assert.equal(obs.id, 55);
      assert.equal(obs.seguimientoId, 10);
    } finally {
      deceModel.findCasoById = originalFindCaso;
      deceModel.updateEstadoCaso = originalUpdateEstado;
      deceModel.findPersonalDeceByUsuarioId = originalFindPersonal;
      deceModel.createObservacion = originalCreateObs;
    }
  });

  // 3. Rutas Express DECE y control RBAC (solo rol DECE)
  await test('Rutas HTTP DECE protegidas por sesión y rol DECE', async () => {
    const originalGetPool = database.getPool;
    const originalKpis = deceModel.getKpis;
    const originalAulas = deceModel.listAulasActivas;
    const originalCasos = deceModel.listCasos;

    let currentMockRole = 'DOCENTE';
    database.getPool = () => ({
      query: async () => ({
        rows: [
          {
            id: 30,
            correo: 'dece@test.local',
            nombres: 'Lucía',
            apellidos: 'Vega',
            activo: true,
            rol: currentMockRole,
            docente_id: currentMockRole === 'DOCENTE' ? 2 : null,
            es_administrador: false,
            docente_activo: currentMockRole === 'DOCENTE' ? true : null
          }
        ]
      })
    });

    deceModel.getKpis = async () => ({ casosActivos: 1, pendienteRevision: 1, enAcompanamiento: 0 });
    deceModel.listAulasActivas = async () => [];
    deceModel.listCasos = async () => [];

    const app = express();
    app.use(express.json());
    app.use(session({ secret: 'dece-test-secret-1234', resave: false, saveUninitialized: false }));
    app.post('/test-session', (req, res) => {
      req.session.user = req.body;
      res.json({ ok: true });
    });
    app.use('/api/dece', deceRoutes);
    app.use(errorHandler);

    const server = await new Promise((resolve) => {
      const s = app.listen(0, '127.0.0.1', () => resolve(s));
    });

    try {
      const { port } = server.address();
      const baseUrl = `http://127.0.0.1:${port}`;

      const unauthRes = await fetch(`${baseUrl}/api/dece/panel`);
      assert.equal(unauthRes.status, 401);

      const sessionRes = await fetch(`${baseUrl}/test-session`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: 30, rol: 'DOCENTE' })
      });
      const cookie = sessionRes.headers.get('set-cookie').split(';')[0];

      currentMockRole = 'DOCENTE';
      const forbiddenRes = await fetch(`${baseUrl}/api/dece/panel`, {
        headers: { Cookie: cookie }
      });
      assert.equal(forbiddenRes.status, 403);

      currentMockRole = 'DECE';
      const okRes = await fetch(`${baseUrl}/api/dece/panel`, {
        headers: { Cookie: cookie }
      });
      assert.equal(okRes.status, 200);
      const body = await okRes.json();
      assert.equal(body.ok, true);
      assert.equal(body.data.kpis.casosActivos, 1);
    } finally {
      await new Promise((resolve) => server.close(resolve));
      database.getPool = originalGetPool;
      deceModel.getKpis = originalKpis;
      deceModel.listAulasActivas = originalAulas;
      deceModel.listCasos = originalCasos;
    }
  });

  console.log(`\nResumen DECE: ${results.filter((r) => r.ok).length}/${results.length} pruebas aprobadas.`);
}

runDeceTests().catch(() => {
  process.exit(1);
});
