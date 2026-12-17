const express = require('express');
const deceController = require('../controllers/deceController');
const { requireAuth, requireRole } = require('../middleware/authMiddleware');

const router = express.Router();

// Acceso exclusivo para el equipo DECE
router.use(requireAuth, requireRole('DECE'));

router.get('/panel', deceController.getPanel);
router.get('/observaciones', deceController.getObservacionesPanel);
router.get('/casos/:seguimientoId', deceController.getCasoDetalle);
router.get('/casos/:seguimientoId/historial', deceController.getCasoHistorial);
router.patch('/casos/:seguimientoId/estado', deceController.actualizarEstado);
router.post('/casos/:seguimientoId/observaciones', deceController.crearObservacion);
router.get('/reportes', deceController.getReportes);
router.get('/reportes/resumen', deceController.getReportesResumen);

module.exports = router;
