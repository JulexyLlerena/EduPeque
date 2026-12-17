const deceService = require('../services/deceService');

async function getPanel(req, res, next) {
  try {
    const data = await deceService.getPanelSeguimiento(req.query);
    res.json({ ok: true, data });
  } catch (error) {
    next(error);
  }
}

async function getCasoDetalle(req, res, next) {
  try {
    const data = await deceService.getDetalleCaso(req.params.seguimientoId);
    res.json({ ok: true, data });
  } catch (error) {
    next(error);
  }
}

async function actualizarEstado(req, res, next) {
  try {
    const data = await deceService.cambiarEstadoCaso(req.params.seguimientoId, req.body);
    res.json({
      ok: true,
      message: 'Estado del caso actualizado correctamente.',
      data
    });
  } catch (error) {
    next(error);
  }
}

async function crearObservacion(req, res, next) {
  try {
    const data = await deceService.agregarObservacion(
      req.user,
      req.params.seguimientoId,
      req.body
    );
    res.status(201).json({
      ok: true,
      message: 'Observación interna registrada correctamente.',
      data
    });
  } catch (error) {
    next(error);
  }
}

async function getReportes(req, res, next) {
  try {
    const reportes = await deceService.getReportes(req.query.periodoLectivo);
    res.json({ ok: true, data: { reportes } });
  } catch (error) {
    next(error);
  }
}

async function getCasoHistorial(req, res, next) {
  try {
    const data = await deceService.getHistorialAlumnoCaso(req.params.seguimientoId, req.query);
    res.json({ ok: true, data });
  } catch (error) {
    next(error);
  }
}

async function getObservacionesPanel(req, res, next) {
  try {
    const data = await deceService.getPanelObservaciones(req.query);
    res.json({ ok: true, data });
  } catch (error) {
    next(error);
  }
}

async function getReportesResumen(req, res, next) {
  try {
    const data = await deceService.getResumenReportes(req.query);
    res.json({ ok: true, data });
  } catch (error) {
    next(error);
  }
}

module.exports = {
  getPanel,
  getCasoDetalle,
  actualizarEstado,
  crearObservacion,
  getReportes,
  getReportesResumen,
  getCasoHistorial,
  getObservacionesPanel
};
