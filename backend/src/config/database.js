const { Pool, types } = require('pg');
const { env } = require('./env');

// Preservar DATE como cadena YYYY-MM-DD sin desfases de zona horaria y BIGINT como entero JS
types.setTypeParser(1082, (val) => val);
types.setTypeParser(20, (val) => (val === null ? null : Number.parseInt(val, 10)));

let pool = null;

function getPool() {
  if (!pool) {
    const poolConfig = {
      host: env.db.host,
      port: env.db.port,
      user: env.db.user,
      password: env.db.password,
      database: env.db.database,
      max: 10,
      idleTimeoutMillis: 30000,
      connectionTimeoutMillis: 10000
    };

    if (env.nodeEnv === 'production') {
      poolConfig.ssl = { rejectUnauthorized: false };
    }

    pool = new Pool(poolConfig);
  }
  return pool;
}

async function testConnection() {
  const currentPool = getPool();
  const client = await currentPool.connect();
  try {
    await client.query('SELECT 1 AS ok');
    return true;
  } finally {
    client.release();
  }
}

async function withTransaction(callback) {
  const currentPool = getPool();
  const client = await currentPool.connect();
  try {
    await client.query('BEGIN');
    const result = await callback(client);
    await client.query('COMMIT');
    return result;
  } catch (error) {
    await client.query('ROLLBACK');
    throw error;
  } finally {
    client.release();
  }
}

async function closePool() {
  if (pool) {
    await pool.end();
    pool = null;
  }
}

module.exports = {
  getPool,
  testConnection,
  withTransaction,
  closePool
};
