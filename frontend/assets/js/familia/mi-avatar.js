import { apiRequest } from '../api.js';
import { showBanner } from '../ui.js';
import { resolvePath } from '../config.js';

const AVATARS = [
  { code: 'menta', label: 'Menta' },
  { code: 'violeta', label: 'Violeta' },
  { code: 'sol', label: 'Sol' },
  { code: 'coral', label: 'Coral' },
  { code: 'melocoton', label: 'Melocotón' },
  { code: 'lila', label: 'Lila' },
  { code: 'cielo', label: 'Cielo' }
];

let selectedCode = 'menta';
let activeAlumnoId = null;

const currentAvatarImg = document.getElementById('currentAvatarImg');
const avatarGreetingTitle = document.getElementById('avatarGreetingTitle');
const avatarLevelText = document.getElementById('avatarLevelText');
const avatarGrid = document.getElementById('avatarGrid');
const btnGuardarAvatar = document.getElementById('btnGuardarAvatar');
const avatarFeedback = document.getElementById('avatarFeedback');
const btnAvatarBack = document.getElementById('btnAvatarBack');
const btnAvatarClose = document.getElementById('btnAvatarClose');

function renderAvatars() {
  while (avatarGrid.firstChild) {
    avatarGrid.removeChild(avatarGrid.firstChild);
  }

  AVATARS.forEach((item) => {
    const isSelected = item.code === selectedCode;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `avatar-option${isSelected ? ' selected' : ''}`;

    const img = document.createElement('img');
    img.src = resolvePath(`/assets/img/avatar-${item.code}.svg`);
    img.alt = item.label;
    img.style.width = '72px';
    img.style.margin = '0 auto 10px';

    const title = document.createElement('div');
    title.style.fontWeight = '800';
    title.textContent = item.label;

    btn.appendChild(img);
    btn.appendChild(title);

    if (isSelected) {
      const check = document.createElement('div');
      check.style.fontSize = '0.78rem';
      check.style.fontWeight = '700';
      check.style.color = 'var(--color-primary)';
      check.textContent = '✓ Elegido';
      btn.appendChild(check);
    }

    btn.addEventListener('click', () => {
      selectedCode = item.code;
      currentAvatarImg.src = resolvePath(`/assets/img/avatar-${item.code}.svg`);
      renderAvatars();
    });

    avatarGrid.appendChild(btn);
  });
}

btnGuardarAvatar.addEventListener('click', async () => {
  if (activeAlumnoId) {
    btnGuardarAvatar.disabled = true;
    try {
      const res = await apiRequest(`/api/infantil/alumnos/${encodeURIComponent(activeAlumnoId)}/avatar`, {
        method: 'PATCH',
        body: JSON.stringify({ avatarCodigo: selectedCode })
      });
      showBanner(avatarFeedback, 'success', res.message || '¡Tu avatar ha sido guardado!');
    } catch (error) {
      showBanner(avatarFeedback, 'error', error.message);
    } finally {
      btnGuardarAvatar.disabled = false;
    }
    return;
  }

  showBanner(
    avatarFeedback,
    'info',
    `Vista previa actualizada al avatar ${selectedCode}. Inicia sesión como representante para guardar tu avatar en PostgreSQL.`
  );
});

renderAvatars();

function applyAuthenticatedAlumno(alumno) {
  activeAlumnoId = alumno.id;
  const backHref = resolvePath(`/pages/familia/mi-aventura.html?alumnoId=${encodeURIComponent(activeAlumnoId)}`);
  if (btnAvatarBack) {
    btnAvatarBack.href = backHref;
  }
  if (btnAvatarClose) {
    btnAvatarClose.href = backHref;
  }

  selectedCode = alumno.avatar_codigo || 'menta';
  currentAvatarImg.src = resolvePath(`/assets/img/avatar-${selectedCode}.svg`);
  if (avatarGreetingTitle) {
    avatarGreetingTitle.textContent = `¡Así soy yo, ${alumno.nombres.split(' ')[0]}!`;
  }
  if (avatarLevelText) {
    avatarLevelText.textContent = `Explorador nivel ${alumno.nivel_explorador || 1} · ${alumno.puntos_aventura || 0} puntos`;
  }
  renderAvatars();
}

(async () => {
  try {
    const meRes = await apiRequest('/api/auth/me');
    const user = meRes?.data?.user;
    if (!user || user.rol !== 'REPRESENTANTE') {
      return;
    }
    const hijosRes = await apiRequest('/api/familia/hijos');
    const hijos = hijosRes?.data?.hijos || [];
    if (hijos.length === 0) {
      return;
    }
    const paramId = new URLSearchParams(window.location.search).get('alumnoId');
    const alumno = hijos.find((h) => String(h.id) === String(paramId)) || hijos[0];
    applyAuthenticatedAlumno(alumno);
  } catch {
    // Modo vista previa sin sesión representante activa
  }
})();
