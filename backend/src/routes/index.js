const express = require('express');
const authRoutes = require('./authRoutes');
const docenteRoutes = require('./docenteRoutes');
const deceRoutes = require('./deceRoutes');

const router = express.Router();

// Registro centralizado de módulos API (un archivo de rutas por módulo para trabajo paralelo en Git)
router.use('/auth', authRoutes);
router.use('/docente', docenteRoutes);
router.use('/dece', deceRoutes);

module.exports = router;
