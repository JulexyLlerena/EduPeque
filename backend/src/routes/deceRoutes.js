const express = require('express');
const deceController = require('../controllers/deceController');
const { requireAuth, requireRole } = require('../middleware/authMiddleware');

const router = express.Router();

// Acceso exclusivo para el equipo DECE (pendiente de conectar en app.js / routes/index.js en integración)
router.use(requireAuth, requireRole('DECE'));

router.get('/panel', deceController.getPanel);
router.get('/casos/:seguimientoId', deceController.getCasoDetalle);
router.patch('/casos/:seguimientoId/estado', deceController.actualizarEstado);
router.post('/casos/:seguimientoId/observaciones', deceController.crearObservacion);

// TODO (siguiente avance): GET /api/dece/reportes para consolidado por aula y periodo

module.exports = router;
