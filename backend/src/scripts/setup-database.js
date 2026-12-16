const fs = require('fs');
const path = require('path');
const readline = require('readline');
const { Client } = require('pg');
const { env } = require('../config/env');

function askQuestion(rl, promptText, hidden = false) {
  return new Promise((resolve) => {
    if (!hidden || !process.stdin.isTTY) {
      rl.question(promptText, (answer) => resolve(answer));
      return;
    }

    const onData = (char) => {
      const str = char.toString('utf8');
      if (str === '\r' || str === '\n' || str === '\u0004') {
        process.stdin.removeListener('data', onData);
      } else {
        readline.clearLine(process.stdout, 0);
        readline.cursorTo(process.stdout, 0);
        process.stdout.write(`${promptText}${'*'.repeat(rl.line.length)}`);
      }
    };

    process.stdin.on('data', onData);
    rl.question(promptText, (answer) => {
      process.stdin.removeListener('data', onData);
      resolve(answer);
    });
  });
}

function escapeIdentifier(identifier) {
  return `"${identifier.replaceAll('"', '""')}"`;
}

function escapeLiteral(value) {
  return `'${value.replaceAll("'", "''")}'`;
}

async function runSetup() {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout
  });

  let adminClient = null;
  let dbClient = null;
  try {
    console.log('=== EduPeque | Inicialización de Base de Datos PostgreSQL ===');
    console.log(`Destino configurado: ${env.db.host}:${env.db.port} -> ${env.db.database}`);

    if (!/^[a-zA-Z0-9_]+$/.test(env.db.database)) {
      throw new Error('El nombre de la base de datos contiene caracteres inválidos.');
    }

    const adminUser =
      process.env.PG_ADMIN_USER ||
      (await askQuestion(rl, 'Usuario administrador PostgreSQL [postgres]: ')) ||
      'postgres';

    const adminPassword =
      process.env.PG_ADMIN_PASSWORD ||
      (await askQuestion(
        rl,
        `Ingresa la contraseña del usuario administrador PostgreSQL (${adminUser}): `,
        true
      ));

    const appUser = env.db.user || (await askQuestion(rl, 'Nombre del usuario de aplicación: '));
    const appPassword =
      env.db.password ||
      (await askQuestion(rl, 'Contraseña para el usuario de aplicación: ', true));

    if (!appUser || !/^[a-zA-Z0-9_]+$/.test(appUser)) {
      throw new Error('El nombre del usuario de aplicación solo puede contener letras, números y guion bajo.');
    }
    if (!appPassword || appPassword.length < 8) {
      throw new Error('La contraseña del usuario de aplicación (mín. 8 caracteres) es obligatoria.');
    }

    adminClient = new Client({
      host: env.db.host,
      port: env.db.port,
      user: adminUser,
      password: adminPassword,
      database: 'postgres'
    });
    await adminClient.connect();

    const dbExistsRes = await adminClient.query(
      'SELECT 1 FROM pg_database WHERE datname = $1 LIMIT 1',
      [env.db.database]
    );
    if (dbExistsRes.rowCount === 0) {
      console.log(`Creando base de datos ${env.db.database}...`);
      await adminClient.query(
        `CREATE DATABASE ${escapeIdentifier(env.db.database)} WITH ENCODING 'UTF8'`
      );
    }

    console.log(`Configurando rol de aplicación con privilegios mínimos (${appUser})...`);
    const roleExistsRes = await adminClient.query(
      'SELECT 1 FROM pg_roles WHERE rolname = $1 LIMIT 1',
      [appUser]
    );
    if (roleExistsRes.rowCount === 0) {
      await adminClient.query(
        `CREATE ROLE ${escapeIdentifier(appUser)} WITH LOGIN PASSWORD ${escapeLiteral(appPassword)}`
      );
    } else {
      await adminClient.query(
        `ALTER ROLE ${escapeIdentifier(appUser)} WITH LOGIN PASSWORD ${escapeLiteral(appPassword)}`
      );
    }

    await adminClient.query(
      `GRANT CONNECT ON DATABASE ${escapeIdentifier(env.db.database)} TO ${escapeIdentifier(appUser)}`
    );
    await adminClient.end();
    adminClient = null;

    dbClient = new Client({
      host: env.db.host,
      port: env.db.port,
      user: adminUser,
      password: adminPassword,
      database: env.db.database
    });
    await dbClient.connect();

    const schemaPath = path.resolve(__dirname, '../../../database/schema.sql');
    const seedPath = path.resolve(__dirname, '../../../database/seed.sql');

    const schemaSql = fs.readFileSync(schemaPath, 'utf8');
    const seedSql = fs.readFileSync(seedPath, 'utf8');

    console.log('Ejecutando schema.sql...');
    await dbClient.query(schemaSql);

    console.log('Ejecutando seed.sql (catálogos sin datos personales)...');
    await dbClient.query(seedSql);

    await dbClient.query(`GRANT USAGE ON SCHEMA public TO ${escapeIdentifier(appUser)}`);
    await dbClient.query(
      `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ${escapeIdentifier(appUser)}`
    );
    await dbClient.query(
      `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ${escapeIdentifier(appUser)}`
    );
    await dbClient.query(
      `ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ${escapeIdentifier(appUser)}`
    );
    await dbClient.query(
      `ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO ${escapeIdentifier(appUser)}`
    );

    console.log('Base de datos edupeque (PostgreSQL) inicializada correctamente.');
  } finally {
    rl.close();
    if (adminClient) {
      await adminClient.end();
    }
    if (dbClient) {
      await dbClient.end();
    }
  }
}

runSetup().catch((error) => {
  console.error('Error al inicializar la base de datos PostgreSQL:', error.message);
  process.exit(1);
});
