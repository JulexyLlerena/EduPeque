const bcrypt = require('bcryptjs');
const docenteModel = require('../models/docenteModel');
const aulaModel = require('../models/aulaModel');
const alumnoModel = require('../models/alumnoModel');
const { AppError } = require('../utils/errors');
const {
  isPlainObject,
  parsePositiveInt,
  parseStrictBoolean,
  normalizeText,
  isValidLength,
  isValidEmail,
  isValidPhone,
  isValidBirthDate,
  isStrongPassword
} = require('../utils/validators');

const VALID_AVATARS = ['menta', 'violeta', 'sol', 'coral', 'melocoton', 'lila', 'cielo'];

function assertPlainPayload(payload) {
  if (!isPlainObject(payload)) {
    throw new AppError(400, 'El cuerpo de la solicitud no es válido.');
  }
}

function assertStrictBoolean(value, fieldLabel) {
  const parsed = parseStrictBoolean(value);
  if (parsed === null) {
    throw new AppError(400, `El campo ${fieldLabel} debe ser booleano (true o false).`);
  }
  return parsed;
}

// ---- Gestión de Docentes ----

async function listDocentes() {
  return docenteModel.findAll();
}

function validateDocenteNamesAndMeta(payload) {
  assertPlainPayload(payload);
  const nombres = normalizeText(payload.nombres);
  const apellidos = normalizeText(payload.apellidos);
  const especialidad = normalizeText(payload.especialidad);
  const telefonoContacto = normalizeText(payload.telefonoContacto);

  if (!isValidLength(nombres, 2, 100) || !isValidLength(apellidos, 2, 100)) {
    throw new AppError(400, 'Nombres y apellidos son obligatorios (entre 2 y 100 caracteres).');
  }
  if (especialidad && !isValidLength(especialidad, 1, 100)) {
    throw new AppError(400, 'La especialidad no debe superar los 100 caracteres.');
  }
  if (!isValidPhone(telefonoContacto)) {
    throw new AppError(400, 'El teléfono de contacto debe tener entre 7 y 20 caracteres válidos.');
  }

  return { nombres, apellidos, especialidad, telefonoContacto };
}

async function createDocente(payload) {
  const { nombres, apellidos, especialidad, telefonoContacto } = validateDocenteNamesAndMeta(payload);
  const correo = normalizeText(payload.correo).toLowerCase();
  const password = payload.password;
  const esAdministrador =
    payload.esAdministrador === undefined
      ? false
      : assertStrictBoolean(payload.esAdministrador, 'esAdministrador');

  if (!isValidEmail(correo)) {
    throw new AppError(400, 'Ingresa un correo electrónico válido (máximo 150 caracteres).');
  }
  if (!isStrongPassword(password)) {
    throw new AppError(400, 'La contraseña debe tener entre 8 y 72 caracteres.');
  }

  const passwordHash = await bcrypt.hash(password, 12);
  try {
    const id = await docenteModel.createDocente({
      correo,
      passwordHash,
      nombres,
      apellidos,
      especialidad,
      telefonoContacto,
      esAdministrador
    });
    return docenteModel.findById(id);
  } catch (error) {
    if (error && error.code === 'ER_DUP_ENTRY') {
      throw new AppError(409, 'Ya existe un usuario registrado con ese correo electrónico.');
    }
    throw error;
  }
}

async function updateDocente(docenteIdParam, payload) {
  const docenteId = parsePositiveInt(docenteIdParam);
  if (!docenteId) {
    throw new AppError(400, 'Identificador de docente inválido.');
  }

  const { nombres, apellidos, especialidad, telefonoContacto } = validateDocenteNamesAndMeta(payload);

  const updated = await docenteModel.updateDocente(docenteId, {
    nombres,
    apellidos,
    especialidad,
    telefonoContacto
  });

  if (!updated) {
    throw new AppError(404, 'Docente no encontrado.');
  }
  return docenteModel.findById(docenteId);
}

async function toggleDocenteStatus(docenteIdParam, activoRaw, currentUser) {
  const docenteId = parsePositiveInt(docenteIdParam);
  if (!docenteId) {
    throw new AppError(400, 'Identificador de docente inválido.');
  }
  const activo = assertStrictBoolean(activoRaw, 'activo');

  if (docenteId === currentUser.docenteId && !activo) {
    throw new AppError(409, 'No puedes desactivar tu propia cuenta administradora activa.');
  }

  const updated = await docenteModel.setDocenteStatus(docenteId, activo);
  if (!updated) {
    throw new AppError(404, 'Docente no encontrado.');
  }
  return docenteModel.findById(docenteId);
}

// ---- Gestión de Aulas ----

function validateAulaPayload(payload) {
  assertPlainPayload(payload);
  const nombre = normalizeText(payload.nombre);
  const nivel = normalizeText(payload.nivel);
  const periodoLectivo = normalizeText(payload.periodoLectivo);
  const hasCapacidad =
    payload.capacidad !== undefined && payload.capacidad !== '' && payload.capacidad !== null;
  const capacidad = hasCapacidad ? parsePositiveInt(payload.capacidad) : null;

  if (!isValidLength(nombre, 2, 80)) {
    throw new AppError(400, 'El nombre del aula debe tener entre 2 y 80 caracteres.');
  }
  if (!isValidLength(nivel, 2, 50)) {
    throw new AppError(400, 'El nivel del aula debe tener entre 2 y 50 caracteres.');
  }
  if (!isValidLength(periodoLectivo, 2, 30)) {
    throw new AppError(400, 'El periodo lectivo debe tener entre 2 y 30 caracteres.');
  }
  if (hasCapacidad && (!capacidad || capacidad > 500)) {
    throw new AppError(400, 'La capacidad debe ser un entero positivo entre 1 y 500.');
  }

  return { nombre, nivel, periodoLectivo, capacidad };
}

async function listAulas() {
  return aulaModel.findAllForAdmin();
}

async function createAula(payload) {
  const aulaData = validateAulaPayload(payload);
  try {
    const id = await aulaModel.createAula(aulaData);
    return aulaModel.findById(id);
  } catch (error) {
    if (error && error.code === 'ER_DUP_ENTRY') {
      throw new AppError(409, 'Ya existe un aula con ese nombre en el periodo lectivo indicado.');
    }
    throw error;
  }
}

async function updateAula(aulaIdParam, payload) {
  const aulaId = parsePositiveInt(aulaIdParam);
  if (!aulaId) {
    throw new AppError(400, 'Identificador de aula inválido.');
  }

  const aulaData = validateAulaPayload(payload);
  if (aulaData.capacidad !== null) {
    const activosEnAula = await aulaModel.countActiveAlumnos(aulaId);
    if (activosEnAula > aulaData.capacidad) {
      throw new AppError(
        409,
        `El aula ya tiene ${activosEnAula} alumnos matriculados; la capacidad no puede ser menor.`
      );
    }
  }

  try {
    const updated = await aulaModel.updateAula(aulaId, aulaData);
    if (!updated) {
      throw new AppError(404, 'Aula no encontrada.');
    }
    return aulaModel.findById(aulaId);
  } catch (error) {
    if (error && error.code === 'ER_DUP_ENTRY') {
      throw new AppError(409, 'Ya existe un aula con ese nombre en el periodo lectivo indicado.');
    }
    throw error;
  }
}

async function toggleAulaStatus(aulaIdParam, activaRaw) {
  const aulaId = parsePositiveInt(aulaIdParam);
  if (!aulaId) {
    throw new AppError(400, 'Identificador de aula inválido.');
  }
  const activa = assertStrictBoolean(activaRaw, 'activa');
  const updated = await aulaModel.setAulaStatus(aulaId, activa);
  if (!updated) {
    throw new AppError(404, 'Aula no encontrada.');
  }
  return aulaModel.findById(aulaId);
}

// ---- Asignaciones Docente-Aula ----

async function listAsignaciones() {
  return aulaModel.listAsignaciones();
}

async function assignDocente(payload) {
  assertPlainPayload(payload);
  const docenteId = parsePositiveInt(payload.docenteId);
  const aulaId = parsePositiveInt(payload.aulaId);
  const esTitular =
    payload.esTitular === undefined ? true : assertStrictBoolean(payload.esTitular, 'esTitular');

  if (!docenteId || !aulaId) {
    throw new AppError(400, 'Debes seleccionar un docente y un aula válidos.');
  }

  const [docente, aula] = await Promise.all([
    docenteModel.findById(docenteId),
    aulaModel.findById(aulaId)
  ]);

  if (!docente || !docente.docente_activo || !docente.usuario_activo) {
    throw new AppError(404, 'Docente no encontrado o inactivo.');
  }
  if (!aula || !aula.activa) {
    throw new AppError(404, 'Aula no encontrada o inactiva.');
  }

  await aulaModel.assignDocenteToAula({ docenteId, aulaId, esTitular });
  return { docenteId, aulaId, esTitular };
}

async function toggleAsignacionStatus(asignacionIdParam, activoRaw) {
  const asignacionId = parsePositiveInt(asignacionIdParam);
  if (!asignacionId) {
    throw new AppError(400, 'Identificador de asignación inválido.');
  }
  const activo = assertStrictBoolean(activoRaw, 'activo');
  const updated = await aulaModel.setAsignacionStatus(asignacionId, activo);
  if (!updated) {
    throw new AppError(404, 'Asignación no encontrada.');
  }
  return { id: asignacionId, activo };
}

// ---- Gestión de Alumnos y Matrículas ----

async function listAlumnos() {
  return alumnoModel.findAllForAdmin();
}

function validateAlumnoBasePayload(payload) {
  assertPlainPayload(payload);
  const nombres = normalizeText(payload.nombres);
  const apellidos = normalizeText(payload.apellidos);
  const fechaNacimiento = normalizeText(payload.fechaNacimiento);
  const hasAvatar =
    payload.avatarCodigo !== undefined && payload.avatarCodigo !== null && payload.avatarCodigo !== '';
  const avatarCodigo = hasAvatar ? normalizeText(payload.avatarCodigo) : 'menta';

  if (!isValidLength(nombres, 2, 100) || !isValidLength(apellidos, 2, 100)) {
    throw new AppError(400, 'Nombres y apellidos del alumno son obligatorios (2 a 100 caracteres).');
  }
  if (!isValidBirthDate(fechaNacimiento)) {
    throw new AppError(400, 'La fecha de nacimiento debe tener formato YYYY-MM-DD válido y no ser futura.');
  }
  if (!VALID_AVATARS.includes(avatarCodigo)) {
    throw new AppError(400, 'El avatar seleccionado no es válido.');
  }

  return { nombres, apellidos, fechaNacimiento, avatarCodigo };
}

async function ensureAulaReadyForMatricula(aulaId, excludeAlumnoId = null) {
  const aula = await aulaModel.findById(aulaId);
  if (!aula || !aula.activa) {
    throw new AppError(404, 'El aula seleccionada no existe o está inactiva.');
  }
  if (aula.capacidad !== null && aula.capacidad !== undefined) {
    const actuales = await aulaModel.countActiveAlumnos(aulaId, excludeAlumnoId);
    if (actuales >= aula.capacidad) {
      throw new AppError(409, `El aula ${aula.nombre} alcanzó su capacidad máxima (${aula.capacidad}).`);
    }
  }
  return aula;
}

async function createAlumno(payload) {
  const baseData = validateAlumnoBasePayload(payload);
  const hasAula = payload.aulaId !== undefined && payload.aulaId !== null && payload.aulaId !== '';
  const aulaId = hasAula ? parsePositiveInt(payload.aulaId) : null;

  if (hasAula && !aulaId) {
    throw new AppError(400, 'Identificador de aula inválido.');
  }
  if (aulaId) {
    await ensureAulaReadyForMatricula(aulaId);
  }

  const id = await alumnoModel.createAlumnoWithMatricula({
    ...baseData,
    aulaId
  });

  return alumnoModel.findByIdWithAula(id);
}

async function updateAlumno(alumnoIdParam, payload) {
  const alumnoId = parsePositiveInt(alumnoIdParam);
  if (!alumnoId) {
    throw new AppError(400, 'Identificador de alumno inválido.');
  }

  const baseData = validateAlumnoBasePayload(payload);
  const updated = await alumnoModel.updateAlumno(alumnoId, baseData);
  if (!updated) {
    throw new AppError(404, 'Alumno no encontrado.');
  }
  return alumnoModel.findByIdWithAula(alumnoId);
}

async function toggleAlumnoStatus(alumnoIdParam, activoRaw) {
  const alumnoId = parsePositiveInt(alumnoIdParam);
  if (!alumnoId) {
    throw new AppError(400, 'Identificador de alumno inválido.');
  }
  const activo = assertStrictBoolean(activoRaw, 'activo');
  const updated = await alumnoModel.setAlumnoStatus(alumnoId, activo);
  if (!updated) {
    throw new AppError(404, 'Alumno no encontrado.');
  }
  return alumnoModel.findByIdWithAula(alumnoId);
}

async function matricularAlumno(alumnoIdParam, payload) {
  assertPlainPayload(payload);
  const alumnoId = parsePositiveInt(alumnoIdParam);
  if (!alumnoId) {
    throw new AppError(400, 'Identificador de alumno inválido.');
  }

  const alumno = await alumnoModel.findByIdWithAula(alumnoId);
  if (!alumno) {
    throw new AppError(404, 'Alumno no encontrado.');
  }

  if (payload.aulaId === null || payload.aulaId === '') {
    await alumnoModel.closeActiveMatricula(alumnoId);
    return alumnoModel.findByIdWithAula(alumnoId);
  }

  const aulaId = parsePositiveInt(payload.aulaId);
  if (!aulaId) {
    throw new AppError(400, 'El identificador de aula no es válido.');
  }
  if (!alumno.activo) {
    throw new AppError(409, 'No se puede matricular a un alumno inactivo.');
  }

  await ensureAulaReadyForMatricula(aulaId, alumnoId);
  await alumnoModel.upsertActiveMatricula(alumnoId, aulaId);
  return alumnoModel.findByIdWithAula(alumnoId);
}

module.exports = {
  listDocentes,
  createDocente,
  updateDocente,
  toggleDocenteStatus,
  listAulas,
  createAula,
  updateAula,
  toggleAulaStatus,
  listAsignaciones,
  assignDocente,
  toggleAsignacionStatus,
  listAlumnos,
  createAlumno,
  updateAlumno,
  toggleAlumnoStatus,
  matricularAlumno
};
