const deceModel = require('../models/deceModel');
const { AppError } = require('../utils/errors');
const { parsePositiveInt, normalizeText } = require('../utils/validators');

const ESTADOS_SEGUIMIENTO = ['PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO', 'CERRADO'];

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

  const updated = await deceModel.updateEstadoCaso(seguimientoId, estado);
  if (!updated) {
    throw new AppError(404, 'Caso de seguimiento no encontrado.');
  }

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

  const personalDeceId = await resolvePersonalDeceId(user);

  const observacionId = await deceModel.createObservacion({
    seguimientoId,
    personalDeceId,
    notaInterna,
    proximoPaso
  });

  // TODO (próxima iteración): actualizar estado automático si estaba PENDIENTE_REVISION
  return {
    id: observacionId,
    seguimientoId,
    notaInterna,
    proximoPaso
  };
}

module.exports = {
  ESTADOS_SEGUIMIENTO,
  getPanelSeguimiento,
  getDetalleCaso,
  cambiarEstadoCaso,
  agregarObservacion
};
