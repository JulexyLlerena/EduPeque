const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const DATE_REGEX = /^\d{4}-\d{2}-\d{2}$/;
const INVITATION_CODE_REGEX = /^[A-Z0-9]{8}$/;
const PHONE_REGEX = /^[0-9+\-\s()]{7,20}$/;

function isPlainObject(value) {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function parsePositiveInt(value) {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') {
    return null;
  }
  const num = Number(value);
  if (!Number.isInteger(num) || num <= 0) {
    return null;
  }
  return num;
}

function parseStrictBoolean(value) {
  if (typeof value === 'boolean') {
    return value;
  }
  return null;
}

function normalizeText(value) {
  if (typeof value !== 'string') {
    return '';
  }
  return value.trim();
}

function isValidLength(value, min, max) {
  if (typeof value !== 'string') {
    return false;
  }
  return value.length >= min && value.length <= max;
}

function isValidEmail(value) {
  const email = normalizeText(value).toLowerCase();
  return email.length > 0 && email.length <= 150 && EMAIL_REGEX.test(email);
}

function isValidPhone(value) {
  const phone = normalizeText(value);
  if (!phone) {
    return true;
  }
  return phone.length <= 20 && PHONE_REGEX.test(phone);
}

function isValidDateString(value) {
  if (typeof value !== 'string' || !DATE_REGEX.test(value)) {
    return false;
  }
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function getTodayIsoLocal() {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function isValidBirthDate(value, minYear = 1900) {
  if (!isValidDateString(value)) {
    return false;
  }
  const year = Number(value.slice(0, 4));
  if (year < minYear) {
    return false;
  }
  return value <= getTodayIsoLocal();
}

function isValidInvitationCode(value) {
  const normalized = normalizeText(value).toUpperCase();
  return INVITATION_CODE_REGEX.test(normalized);
}

function isStrongPassword(password) {
  if (typeof password !== 'string') {
    return false;
  }
  return password.length >= 8 && password.length <= 72;
}

module.exports = {
  isPlainObject,
  parsePositiveInt,
  parseStrictBoolean,
  normalizeText,
  isValidLength,
  isValidEmail,
  isValidPhone,
  isValidDateString,
  isValidBirthDate,
  isValidInvitationCode,
  isStrongPassword
};
