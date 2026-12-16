const { AppError } = require('../utils/errors');

const PG_BAD_REQUEST_CODES = new Set(['22001', '23502', '22P02', '22007', '22008', '23514']);

function mapDatabaseError(err) {
  if (!err || !err.code) {
    return null;
  }
  if (err.code === '23505') {
    return { statusCode: 409, message: 'Ya existe un registro con ese valor único.' };
  }
  if (PG_BAD_REQUEST_CODES.has(err.code)) {
    return {
      statusCode: 400,
      message: 'Uno o más campos exceden la longitud permitida o tienen formato inválido.'
    };
  }
  if (err.code === '23503') {
    return { statusCode: 400, message: 'El recurso relacionado especificado no existe.' };
  }
  return null;
}

function notFoundHandler(req, res, next) {
  if (req.path.startsWith('/api/')) {
    return next(new AppError(404, 'Recurso de API no encontrado.'));
  }
  return res.status(404).send('Recurso no encontrado.');
}

function errorHandler(err, req, res, _next) {
  if (err instanceof AppError) {
    return res.status(err.statusCode).json({
      ok: false,
      message: err.message,
      ...(err.details ? { details: err.details } : {})
    });
  }

  const dbError = mapDatabaseError(err);
  if (dbError) {
    return res.status(dbError.statusCode).json({
      ok: false,
      message: dbError.message
    });
  }

  if (err && err.type === 'entity.parse.failed') {
    return res.status(400).json({
      ok: false,
      message: 'El cuerpo JSON enviado no es válido.'
    });
  }

  console.error('[EduPeque Error]', err);
  return res.status(500).json({
    ok: false,
    message: 'Ocurrió un error interno en el servidor.'
  });
}

module.exports = {
  notFoundHandler,
  errorHandler
};
