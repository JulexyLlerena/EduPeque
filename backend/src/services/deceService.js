const deceModel = require('../models/deceModel');
const conductaModel = require('../models/conductaModel');
const { AppError } = require('../utils/errors');
const { parsePositiveInt, normalizeText, isValidDateString } = require('../utils/validators');

const ESTADOS_SEGUIMIENTO = ['PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO', 'CERRADO'];
const ALLOWED_TRANSITIONS = {
  PENDIENTE_REVISION: new Set(['PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO', 'CERRADO']),
  EN_ACOMPANAMIENTO: new Set(['PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO', 'CERRADO']),
  CERRADO: new Set(['CERRADO', 'EN_ACOMPANAMIENTO'])
};

async function getPanelSeguimiento(query = {}) {
  const aulaId = query.aulaId ? parsePositiveInt(query.aulaId) : null;
  if (query.aulaId && !aulaId) {
    throw new AppError(400, 'Identificador de aula inválido.');
  }

  const estado = query.estado ? normalizeText(query.estado).toUpperCase() : null;
  if (estado && !ESTADOS_SEGUIMIENTO.includes(estado)) {
    throw new AppError(400, 'El estado de seguimiento seleccionado no es válido.');
  }

  const [kpis, aulas, casos] = await Promise.all([
    deceModel.getKpis(),
    deceModel.listAulasActivas(),
    deceModel.listCasos({ aulaId, estado })
  ]);

  return {
    kpis,
    aulas,
    casos
  };
}

async function getDetalleCaso(seguimientoIdParam) {
  const seguimientoId = parsePositiveInt(seguimientoIdParam);
  if (!seguimientoId) {
    throw new AppError(400, 'Identificador de seguimiento inválido.');
  }

  const caso = await deceModel.findCasoById(seguimientoId);
  if (!caso) {
    throw new AppError(404, 'Caso de seguimiento no encontrado.');
  }

  const observaciones = await deceModel.listObservacionesBySeguimiento(seguimientoId);
  return {
    caso,
    observaciones
  };
}

async function cambiarEstadoCaso(seguimientoIdParam, payload = {}) {
  const seguimientoId = parsePositiveInt(seguimientoIdParam);
  if (!seguimientoId) {
    throw new AppError(400, 'Identificador de seguimiento inválido.');
  }

  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new AppError(400, 'Los datos enviados no son válidos.');
  }

  const estado = normalizeText(payload.estado).toUpperCase();
  if (!ESTADOS_SEGUIMIENTO.includes(estado)) {
    throw new AppError(
      400,
      'El estado debe ser PENDIENTE_REVISION, EN_ACOMPANAMIENTO o CERRADO.'
    );
  }

  const caso = await deceModel.findCasoById(seguimientoId);
  if (!caso) {
    throw new AppError(404, 'Caso de seguimiento no encontrado.');
  }

  const permitidos = ALLOWED_TRANSITIONS[caso.estado] || new Set();
  if (!permitidos.has(estado)) {
    throw new AppError(409, 'Un caso cerrado solo puede reabrirse al estado EN_ACOMPANAMIENTO.');
  }

  await deceModel.updateEstadoCaso(seguimientoId, estado);

  return {
    id: seguimientoId,
    estado
  };
}

function validateObservacionPayload(payload) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new AppError(400, 'Los datos de la observación no son válidos.');
  }

  const notaInterna = normalizeText(payload.notaInterna);
  const proximoPaso = normalizeText(payload.proximoPaso);

  if (notaInterna.length < 5 || notaInterna.length > 2000) {
    throw new AppError(400, 'La nota interna debe tener entre 5 y 2000 caracteres.');
  }
  if (proximoPaso.length > 300) {
    throw new AppError(400, 'El próximo paso no puede superar los 300 caracteres.');
  }

  return {
    notaInterna,
    proximoPaso: proximoPaso || null
  };
}

async function resolvePersonalDeceId(user) {
  if (user && user.personalDeceId) {
    return user.personalDeceId;
  }
  if (user && user.id) {
    const perfil = await deceModel.findPersonalDeceByUsuarioId(user.id);
    if (perfil) {
      return perfil.id;
    }
  }
  throw new AppError(403, 'Tu cuenta no tiene un perfil activo en el equipo DECE.');
}

async function agregarObservacion(user, seguimientoIdParam, payload = {}) {
  const seguimientoId = parsePositiveInt(seguimientoIdParam);
  if (!seguimientoId) {
    throw new AppError(400, 'Identificador de seguimiento inválido.');
  }

  const { notaInterna, proximoPaso } = validateObservacionPayload(payload);

  const caso = await deceModel.findCasoById(seguimientoId);
  if (!caso) {
    throw new AppError(404, 'Caso de seguimiento no encontrado.');
  }
  if (caso.estado === 'CERRADO') {
    throw new AppError(
      409,
      'No se pueden agregar observaciones a un caso cerrado; reábrelo primero a EN_ACOMPANAMIENTO.'
    );
  }

  const personalDeceId = await resolvePersonalDeceId(user);

  const observacionId = await deceModel.createObservacion({
    seguimientoId,
    personalDeceId,
    notaInterna,
    proximoPaso
  });

  const casoActualizado = await deceModel.findCasoById(seguimientoId);
  return {
    id: observacionId,
    seguimientoId,
    notaInterna,
    proximoPaso,
    estado: casoActualizado ? casoActualizado.estado : caso.estado
  };
}

async function getReportes(periodoLectivo = null) {
  const cleanPeriodo = periodoLectivo ? normalizeText(periodoLectivo).slice(0, 30) : null;
  return deceModel.getConsolidadoPorAula(cleanPeriodo || null);
}

function parseCasoHistorialFilters(query = {}) {
  const fechaInicio = query.fechaInicio ? normalizeText(query.fechaInicio) : null;
  const fechaFin = query.fechaFin ? normalizeText(query.fechaFin) : null;
  const categoriaId = query.categoriaId ? parsePositiveInt(query.categoriaId) : null;

  if (fechaInicio && !isValidDateString(fechaInicio)) {
    throw new AppError(400, 'La fecha de inicio debe tener formato YYYY-MM-DD.');
  }
  if (fechaFin && !isValidDateString(fechaFin)) {
    throw new AppError(400, 'La fecha de fin debe tener formato YYYY-MM-DD.');
  }
  if (fechaInicio && fechaFin && fechaInicio > fechaFin) {
    throw new AppError(400, 'La fecha de inicio no puede ser posterior a la fecha de fin.');
  }
  if (query.categoriaId && !categoriaId) {
    throw new AppError(400, 'La categoría seleccionada no es válida.');
  }

  const page = Math.min(parsePositiveInt(query.page) || 1, 100);
  return { fechaInicio, fechaFin, categoriaId, page, pageSize: 6 };
}

async function getHistorialAlumnoCaso(seguimientoIdParam, query = {}) {
  const seguimientoId = parsePositiveInt(seguimientoIdParam);
  if (!seguimientoId) {
    throw new AppError(400, 'Identificador de seguimiento inválido.');
  }

  const caso = await deceModel.findCasoById(seguimientoId);
  if (!caso) {
    throw new AppError(404, 'Caso de seguimiento no encontrado.');
  }

  const filters = parseCasoHistorialFilters(query);
  const historial = await conductaModel.getHistorialAlumno({
    alumnoId: caso.alumno_id,
    ...filters
  });

  const total = historial.kpis.registrosTotales;
  const totalPages = Math.max(1, Math.ceil(total / filters.pageSize));
  return {
    caso,
    kpis: historial.kpis,
    registros: {
      total,
      page: Math.min(filters.page, totalPages),
      pageSize: filters.pageSize,
      totalPages,
      items: historial.items
    }
  };
}

function parseOptionalPositiveId(rawValue, errorMessage) {
  if (!rawValue) {
    return null;
  }
  const parsed = parsePositiveInt(rawValue);
  if (!parsed) {
    throw new AppError(400, errorMessage);
  }
  return parsed;
}

function parseOptionalDateRange(rawInicio, rawFin) {
  const fechaInicio = rawInicio ? normalizeText(rawInicio) : null;
  const fechaFin = rawFin ? normalizeText(rawFin) : null;
  if (fechaInicio && !isValidDateString(fechaInicio)) {
    throw new AppError(400, 'La fecha de inicio debe tener formato YYYY-MM-DD.');
  }
  if (fechaFin && !isValidDateString(fechaFin)) {
    throw new AppError(400, 'La fecha de fin debe tener formato YYYY-MM-DD.');
  }
  if (fechaInicio && fechaFin && fechaInicio > fechaFin) {
    throw new AppError(400, 'La fecha de inicio no puede ser posterior a la fecha de fin.');
  }
  return { fechaInicio, fechaFin };
}

function parseObservacionesFilters(query = {}) {
  const aulaId = parseOptionalPositiveId(query.aulaId, 'Identificador de aula inválido.');
  const personalDeceId = parseOptionalPositiveId(query.personalDeceId, 'Identificador de orientador inválido.');
  const estado = query.estado ? normalizeText(query.estado).toUpperCase() : null;
  if (estado && !ESTADOS_SEGUIMIENTO.includes(estado)) {
    throw new AppError(400, 'El estado de seguimiento seleccionado no es válido.');
  }

  const { fechaInicio, fechaFin } = parseOptionalDateRange(query.fechaInicio, query.fechaFin);
  const search = query.search ? normalizeText(query.search).slice(0, 100) : '';
  const soloConProximoPaso = query.soloConProximoPaso === 'true' || query.soloConProximoPaso === '1';
  const page = Math.min(parsePositiveInt(query.page) || 1, 200);
  const pageSize = Math.min(parsePositiveInt(query.pageSize) || 8, 50);

  return {
    aulaId,
    estado,
    personalDeceId,
    search,
    fechaInicio,
    fechaFin,
    soloConProximoPaso,
    page,
    pageSize
  };
}

async function getPanelObservaciones(query = {}) {
  const filters = parseObservacionesFilters(query);

  const [kpis, aulas, orientadores, casos, obsResult] = await Promise.all([
    deceModel.getObservacionesKpis(),
    deceModel.listAulasActivas(),
    deceModel.listPersonalDeceActivo(),
    deceModel.listCasos({}),
    deceModel.listObservacionesPanel(filters)
  ]);

  const casosAbiertos = casos.filter((item) => item.estado !== 'CERRADO');
  const totalPages = Math.max(1, Math.ceil(obsResult.total / filters.pageSize));

  return {
    kpis,
    aulas,
    orientadores,
    casosAbiertos,
    observaciones: {
      total: obsResult.total,
      page: Math.min(filters.page, totalPages),
      pageSize: filters.pageSize,
      totalPages,
      items: obsResult.items
    }
  };
}

async function getResumenReportes(query = {}) {
  const periodoLectivo = query.periodoLectivo ? normalizeText(query.periodoLectivo).slice(0, 30) : null;
  const nivel = query.nivel ? normalizeText(query.nivel).slice(0, 50) : null;
  const { fechaInicio, fechaFin } = parseOptionalDateRange(query.fechaInicio, query.fechaFin);

  const filters = {
    periodoLectivo: periodoLectivo || null,
    nivel: nivel || null,
    fechaInicio,
    fechaFin
  };

  const [catalogos, aulaYResumen, detalleAnalitico] = await Promise.all([
    deceModel.listReportesCatalogos(),
    deceModel.getReportesPorAulaAndKpis(filters),
    deceModel.getReportesPorCategoriaAndOrientador(filters)
  ]);

  return {
    filtros: filters,
    catalogos,
    kpis: aulaYResumen.kpis,
    porAula: aulaYResumen.porAula,
    porCategoria: detalleAnalitico.porCategoria,
    porOrientador: detalleAnalitico.porOrientador,
    casosPrioritarios: detalleAnalitico.casosPrioritarios
  };
}

module.exports = {
  ESTADOS_SEGUIMIENTO,
  getPanelSeguimiento,
  getDetalleCaso,
  cambiarEstadoCaso,
  agregarObservacion,
  getReportes,
  getResumenReportes,
  getHistorialAlumnoCaso,
  getPanelObservaciones
};
