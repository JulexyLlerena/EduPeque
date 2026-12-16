const session = require('express-session');
const connectPgSimple = require('connect-pg-simple');
const { env } = require('./env');
const { getPool } = require('./database');

function createSessionMiddleware() {
  const PgSessionStore = connectPgSimple(session);
  const sessionStore = new PgSessionStore({
    pool: getPool(),
    tableName: 'sessions',
    createTableIfMissing: false,
    ttl: Math.floor(env.session.maxAgeMs / 1000),
    pruneSessionInterval: 900
  });

  return session({
    name: 'edupeque.sid',
    secret: env.session.secret,
    store: sessionStore,
    resave: false,
    saveUninitialized: false,
    rolling: true,
    cookie: {
      httpOnly: true,
      sameSite: env.nodeEnv === 'production' ? 'none' : 'lax',
      secure: env.nodeEnv === 'production',
      maxAge: env.session.maxAgeMs
    }
  });
}

module.exports = {
  createSessionMiddleware
};
