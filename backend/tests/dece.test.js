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

      deceModel.findCasoById = async () => ({ id: 10, estado: 'CERRADO' });
      await assert.rejects(
        () => deceService.cambiarEstadoCaso('10', { estado: 'PENDIENTE_REVISION' }),
        { statusCode: 409 }
      );
      await assert.rejects(
        () => deceService.agregarObservacion({ id: 30 }, '10', { notaInterna: 'Caso cerrado.' }),
        { statusCode: 409 }
      );

      deceModel.findCasoById = async (id) => (id === 10 ? { id: 10, estado: 'PENDIENTE_REVISION' } : null);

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
            docente_activo: currentMockRole === 'DOCENTE' ? true : null,
            personal_dece_id: currentMockRole === 'DECE' ? 4 : null,
            dece_activo: currentMockRole === 'DECE' ? true : null
          }
        ]
      })
    });

    const originalReportes = deceModel.getConsolidadoPorAula;
    const originalObsKpis = deceModel.getObservacionesKpis;
    const originalOrientadores = deceModel.listPersonalDeceActivo;
    const originalObsPanel = deceModel.listObservacionesPanel;
    const originalReportCatalogos = deceModel.listReportesCatalogos;
    const originalReportAulas = deceModel.getReportesPorAulaAndKpis;
    const originalReportDetalle = deceModel.getReportesPorCategoriaAndOrientador;
    deceModel.getKpis = async () => ({ casosActivos: 1, pendienteRevision: 1, enAcompanamiento: 0 });
    deceModel.listAulasActivas = async () => [];
    deceModel.listCasos = async () => [];
    deceModel.getConsolidadoPorAula = async () => [{ aula_id: 1, aula_nombre: 'Aula Girasoles', total_casos: 1 }];
    deceModel.getObservacionesKpis = async () => ({
      totalObservaciones: 4,
      conProximoPaso: 2,
      casosConObservaciones: 2,
      ultimos7Dias: 3
    });
    deceModel.listPersonalDeceActivo = async () => [{ id: 1, cargo: 'Psicólogo DECE', nombre_completo: 'Ana López' }];
    deceModel.listObservacionesPanel = async () => ({
      total: 1,
      items: [{ id: 10, seguimiento_id: 5, nota_interna: 'Seguimiento familiar', proximo_paso: 'Entrevista' }]
    });
    deceModel.listReportesCatalogos = async () => ({ periodos: ['2025-2026'], niveles: ['Inicial 1'] });
    deceModel.getReportesPorAulaAndKpis = async () => ({
      kpis: { totalCasos: 5, casosActivos: 3, pendienteRevision: 1, enAcompanamiento: 2, cerrados: 2, tasaCierrePorcentaje: 40, totalObservaciones: 6, promedioConductual: 3.2 },
      porAula: [{ aula_id: 1, aula_nombre: 'Aula Girasoles', aula_nivel: 'Inicial 1', periodo_lectivo: '2025-2026', total_casos: 5 }]
    });
    deceModel.getReportesPorCategoriaAndOrientador = async () => ({
      porCategoria: [{ categoria_id: 1, categoria_nombre: 'Regulación emocional', total_registros_derivados: 4, alumnos_unicos: 3, promedio_puntaje: 2.5 }],
      porOrientador: [{ personal_dece_id: 1, nombre_completo: 'Ana López', cargo: 'Psicóloga', total_observaciones: 6, casos_atendidos: 3, con_proximo_paso: 4 }],
      casosPrioritarios: []
    });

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

      const repRes = await fetch(`${baseUrl}/api/dece/reportes`, {
        headers: { Cookie: cookie }
      });
      assert.equal(repRes.status, 200);
      const repBody = await repRes.json();
      assert.equal(repBody.data.reportes.length, 1);

      const obsRes = await fetch(`${baseUrl}/api/dece/observaciones?soloConProximoPaso=true`, {
        headers: { Cookie: cookie }
      });
      assert.equal(obsRes.status, 200);
      const obsBody = await obsRes.json();
      assert.equal(obsBody.ok, true);
      assert.equal(obsBody.data.kpis.totalObservaciones, 4);
      assert.equal(obsBody.data.orientadores.length, 1);
      assert.equal(obsBody.data.observaciones.items.length, 1);

      const repResRes = await fetch(`${baseUrl}/api/dece/reportes/resumen?periodoLectivo=2025-2026`, {
        headers: { Cookie: cookie }
      });
      assert.equal(repResRes.status, 200);
      const repResBody = await repResRes.json();
      assert.equal(repResBody.ok, true);
      assert.equal(repResBody.data.kpis.totalCasos, 5);
      assert.equal(repResBody.data.porAula.length, 1);
    } finally {
      await new Promise((resolve) => server.close(resolve));
      database.getPool = originalGetPool;
      deceModel.getKpis = originalKpis;
      deceModel.listAulasActivas = originalAulas;
      deceModel.listCasos = originalCasos;
      deceModel.getConsolidadoPorAula = originalReportes;
      deceModel.getObservacionesKpis = originalObsKpis;
      deceModel.listPersonalDeceActivo = originalOrientadores;
      deceModel.listObservacionesPanel = originalObsPanel;
      deceModel.listReportesCatalogos = originalReportCatalogos;
      deceModel.getReportesPorAulaAndKpis = originalReportAulas;
      deceModel.getReportesPorCategoriaAndOrientador = originalReportDetalle;
    }
  });

  // 4. Validación y armado del panel de observaciones DECE
  await test('deceService.getPanelObservaciones valida filtros y arma respuesta paginada', async () => {
    const originalObsKpis = deceModel.getObservacionesKpis;
    const originalAulas = deceModel.listAulasActivas;
    const originalOrientadores = deceModel.listPersonalDeceActivo;
    const originalCasos = deceModel.listCasos;
    const originalObsPanel = deceModel.listObservacionesPanel;

    deceModel.getObservacionesKpis = async () => ({
      totalObservaciones: 2,
      conProximoPaso: 1,
      casosConObservaciones: 1,
      ultimos7Dias: 2
    });
    deceModel.listAulasActivas = async () => [{ id: 1, nombre: 'Aula Girasoles', nivel: 'Inicial 1' }];
    deceModel.listPersonalDeceActivo = async () => [{ id: 2, cargo: 'Trabajador Social', nombre_completo: 'Carlos Vera' }];
    deceModel.listCasos = async () => [
      { id: 11, estado: 'EN_ACOMPANAMIENTO', alumno_nombres: 'Mia', alumno_apellidos: 'Paz' },
      { id: 12, estado: 'CERRADO', alumno_nombres: 'Leo', alumno_apellidos: 'Ruiz' }
    ];
    deceModel.listObservacionesPanel = async (filters) => {
      assert.equal(filters.soloConProximoPaso, true);
      assert.equal(filters.estado, 'EN_ACOMPANAMIENTO');
      return { total: 2, items: [{ id: 1, nota_interna: 'Nota 1' }, { id: 2, nota_interna: 'Nota 2' }] };
    };

    try {
      await assert.rejects(
        () => deceService.getPanelObservaciones({ aulaId: 'abc' }),
        /Identificador de aula inválido/
      );
      await assert.rejects(
        () => deceService.getPanelObservaciones({ personalDeceId: '0' }),
        /Identificador de orientador inválido/
      );
      await assert.rejects(
        () => deceService.getPanelObservaciones({ fechaInicio: '2026-10-10', fechaFin: '2026-10-01' }),
        /fecha de inicio no puede ser posterior/
      );

      const panel = await deceService.getPanelObservaciones({
        estado: 'en_acompanamiento',
        soloConProximoPaso: 'true',
        page: '1',
        pageSize: '8'
      });

      assert.equal(panel.kpis.totalObservaciones, 2);
      assert.equal(panel.casosAbiertos.length, 1);
      assert.equal(panel.casosAbiertos[0].id, 11);
      assert.equal(panel.observaciones.total, 2);
      assert.equal(panel.observaciones.totalPages, 1);
    } finally {
      deceModel.getObservacionesKpis = originalObsKpis;
      deceModel.listAulasActivas = originalAulas;
      deceModel.listPersonalDeceActivo = originalOrientadores;
      deceModel.listCasos = originalCasos;
      deceModel.listObservacionesPanel = originalObsPanel;
    }
  });

  // 5. Resumen analítico de reportes DECE
  await test('deceService.getResumenReportes valida fechas y consolida indicadores', async () => {
    const originalCatalogos = deceModel.listReportesCatalogos;
    const originalPorAula = deceModel.getReportesPorAulaAndKpis;
    const originalDetalle = deceModel.getReportesPorCategoriaAndOrientador;

    deceModel.listReportesCatalogos = async () => ({
      periodos: ['2025-2026'],
      niveles: ['Inicial 1', 'Inicial 2']
    });
    deceModel.getReportesPorAulaAndKpis = async (filters) => {
      assert.equal(filters.periodoLectivo, '2025-2026');
      assert.equal(filters.nivel, 'Inicial 1');
      return {
        kpis: { totalCasos: 10, casosActivos: 6, pendienteRevision: 2, enAcompanamiento: 4, cerrados: 4, tasaCierrePorcentaje: 40, totalObservaciones: 12, promedioConductual: 3.1 },
        porAula: [{ aula_id: 2, aula_nombre: 'Aula Estrellas', total_casos: 10 }]
      };
    };
    deceModel.getReportesPorCategoriaAndOrientador = async () => ({
      porCategoria: [{ categoria_id: 1, categoria_nombre: 'Convivencia', total_registros_derivados: 8 }],
      porOrientador: [{ personal_dece_id: 1, nombre_completo: 'Carlos Vera', total_observaciones: 12 }],
      casosPrioritarios: [{ id: 21, estado: 'PENDIENTE_REVISION' }]
    });

    try {
      await assert.rejects(
        () => deceService.getResumenReportes({ fechaInicio: '2026-12-10', fechaFin: '2026-12-01' }),
        /fecha de inicio no puede ser posterior/
      );

      const resumen = await deceService.getResumenReportes({
        periodoLectivo: '2025-2026',
        nivel: 'Inicial 1'
      });

      assert.equal(resumen.kpis.tasaCierrePorcentaje, 40);
      assert.equal(resumen.porAula.length, 1);
      assert.equal(resumen.porCategoria.length, 1);
      assert.equal(resumen.porOrientador.length, 1);
      assert.equal(resumen.casosPrioritarios.length, 1);
    } finally {
      deceModel.listReportesCatalogos = originalCatalogos;
      deceModel.getReportesPorAulaAndKpis = originalPorAula;
      deceModel.getReportesPorCategoriaAndOrientador = originalDetalle;
    }
  });

  console.log(`\nResumen DECE: ${results.filter((r) => r.ok).length}/${results.length} pruebas aprobadas.`);
}

runDeceTests().catch(() => {
  process.exit(1);
});
