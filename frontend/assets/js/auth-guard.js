import { resolvePath } from './config.js';
import { apiRequest } from './api.js';

const ROLE_LABELS = {
  DOCENTE: 'Docente',
  REPRESENTANTE: 'Representante',
  DECE: 'Equipo DECE'
};

function renderTopbarUser(user) {
  const userLabel = document.getElementById('topbarUserLabel');
  if (userLabel) {
    const roleLabel =
      user.rol === 'DOCENTE' && user.esAdministrador
        ? 'Docente Administrador'
        : ROLE_LABELS[user.rol] || user.rol;
    userLabel.textContent = `${user.nombres} ${user.apellidos} · ${roleLabel}`;
  }

  const adminNav = document.getElementById('navAdminItem');
  if (adminNav) {
    adminNav.classList.toggle('hidden', !user.esAdministrador);
  }
}

function bindLogoutButton() {
  const logoutBtn = document.getElementById('btnLogout');
  if (!logoutBtn) {
    return;
  }
  logoutBtn.addEventListener('click', async () => {
    try {
      await apiRequest('/api/auth/logout', { method: 'POST' });
    } finally {
      window.location.href = resolvePath('/index.html');
    }
  });
}

export async function requireRoleSession({ allowedRoles = [], requireAdmin = false } = {}) {
  try {
    const res = await apiRequest('/api/auth/me');
    const user = res?.data?.user;

    if (!user || (allowedRoles.length > 0 && !allowedRoles.includes(user.rol))) {
      window.location.href = resolvePath('/index.html');
      return null;
    }

    if (requireAdmin && !user.esAdministrador) {
      window.location.href = resolvePath('/pages/docente/mi-aula.html');
      return null;
    }

    renderTopbarUser(user);
    bindLogoutButton();

    return user;
  } catch {
    window.location.href = resolvePath('/index.html');
    return null;
  }
}

export async function requireDocenteSession({ requireAdmin = false } = {}) {
  return requireRoleSession({ allowedRoles: ['DOCENTE'], requireAdmin });
}
