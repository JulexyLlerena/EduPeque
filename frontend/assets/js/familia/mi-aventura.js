import { apiRequest } from '../api.js';
import { resolvePath } from '../config.js';
import { clearElement, getAvatarPath } from '../ui.js';

const misionModal = document.getElementById('misionModal');
const btnAbrirMision = document.getElementById('btnAbrirMision');
const btnAceptarMision = document.getElementById('btnAceptarMision');
const btnCerrarMision = document.getElementById('btnCerrarMision');

const kidsChildSelectorWrap = document.getElementById('kidsChildSelectorWrap');
const kidsChildSelect = document.getElementById('kidsChildSelect');
const kidsAvatarImg = document.getElementById('kidsAvatarImg');
const kidsGreetingTitle = document.getElementById('kidsGreetingTitle');
const kidsAulaSub = document.getElementById('kidsAulaSub');
const kidsLevelBadge = document.getElementById('kidsLevelBadge');
const kidsPointsLabel = document.getElementById('kidsPointsLabel');
const missionTag = document.getElementById('missionTag');
const missionTitle = document.getElementById('missionTitle');
const missionDesc = document.getElementById('missionDesc');
const missionModalTitle = document.getElementById('missionModalTitle');
const missionStepsList = document.getElementById('missionStepsList');
const kidsAchievementsList = document.getElementById('kidsAchievementsList');
const btnVamosAJugar = document.getElementById('btnVamosAJugar');

const state = {
  authenticated: false,
  alumnoId: null,
  activeMission: null
};

function closeMisionModal() {
  misionModal.classList.add('hidden');
}

function updateNavLinksWithAlumno() {
  const suffix = state.alumnoId ? `?alumnoId=${encodeURIComponent(state.alumnoId)}` : '';
  document.querySelectorAll('.kids-nav-pills a').forEach((link) => {
    const href = link.getAttribute('href') || '';
    if (href.includes('mi-avatar.html') || href.includes('juego-memoria.html') || href.includes('mi-aventura.html')) {
      const base = href.split('?')[0];
      link.setAttribute('href', `${base}${suffix}`);
    }
  });
  if (btnVamosAJugar) {
    btnVamosAJugar.setAttribute('href', resolvePath(`/pages/familia/juego-memoria.html${suffix}`));
  }
}

function renderInsignias(insignias) {
  if (!kidsAchievementsList || !Array.isArray(insignias) || insignias.length === 0) {
    return;
  }
  clearElement(kidsAchievementsList);
  const bgMap = {
    yellow: 'var(--color-yellow)',
    mint: 'var(--color-mint)',
    lavender: 'var(--color-lavender)'
  };
  insignias.forEach((ins) => {
    const card = document.createElement('div');
    card.style.background = bgMap[ins.color_tema] || 'var(--color-lavender)';
    card.style.padding = '12px 14px';
    card.style.borderRadius = '12px';
    const title = document.createElement('div');
    title.style.fontWeight = '800';
    title.style.fontSize = '0.9rem';
    title.textContent = `★ ${ins.nombre}`;
    const desc = document.createElement('div');
    desc.className = 'text-secondary';
    desc.style.fontSize = '0.82rem';
    desc.textContent = ins.descripcion;
    card.appendChild(title);
    card.appendChild(desc);
    kidsAchievementsList.appendChild(card);
  });
}

function formatKidsAulaSuffix(al) {
  if (!al.aula_nombre) {
    return '';
  }
  const par = al.aula_paralelo ? ` "${al.aula_paralelo}"` : '';
  const curso = al.aula_curso ? ` (${al.aula_curso}${par})` : '';
  return ` · Aula ${al.aula_nombre}${curso}`;
}

function renderMissionSummary(misiones) {
  const pendingMission = misiones.find((m) => m.progreso_estado !== 'COMPLETADA') || misiones[0] || null;
  state.activeMission = pendingMission;
  if (!pendingMission) {
    return;
  }

  missionTag.textContent = `TU MISIÓN DE HOY · ${(pendingMission.categoria_nombre || 'AVENTURA').toUpperCase()}`;
  missionTitle.textContent = pendingMission.titulo;
  missionDesc.textContent = pendingMission.descripcion;
  missionModalTitle.textContent = pendingMission.titulo;
  btnAbrirMision.textContent =
    pendingMission.progreso_estado === 'COMPLETADA'
      ? '✓ Misión completada (ver pasos)'
      : '¡Comenzar mi misión!';

  if (Array.isArray(pendingMission.pasos_json) && pendingMission.pasos_json.length > 0) {
    clearElement(missionStepsList);
    pendingMission.pasos_json.forEach((step) => {
      const li = document.createElement('li');
      li.textContent = step;
      missionStepsList.appendChild(li);
    });
  }
}

function renderAventura(data) {
  const al = data.alumno;
  if (!al) {
    return;
  }
  kidsAvatarImg.src = getAvatarPath(al.avatar_codigo);
  kidsGreetingTitle.textContent = `¡Hola, ${al.nombres.split(' ')[0]}!`;
  kidsAulaSub.textContent = `¿Listo para una nueva aventura? ¡Lumo te está esperando!${formatKidsAulaSuffix(al)}`;
  kidsLevelBadge.textContent = `★ Explorador nivel ${al.nivel_explorador || 1}`;
  kidsPointsLabel.textContent = `${al.puntos_aventura || 0} puntos de aventura`;

  renderMissionSummary(data.misiones || []);
  renderInsignias(data.insignias || []);
}

async function loadAlumnoAventura(alumnoId) {
  state.alumnoId = Number(alumnoId);
  updateNavLinksWithAlumno();
  const res = await apiRequest(`/api/infantil/alumnos/${encodeURIComponent(state.alumnoId)}/aventura`);
  renderAventura(res.data);
}

btnAbrirMision.addEventListener('click', async () => {
  if (state.authenticated && state.alumnoId && state.activeMission && !state.activeMission.progreso_estado) {
    try {
      await apiRequest(
        `/api/infantil/alumnos/${encodeURIComponent(state.alumnoId)}/misiones/${encodeURIComponent(state.activeMission.id)}/iniciar`,
        { method: 'POST' }
      );
      state.activeMission.progreso_estado = 'EN_PROGRESO';
    } catch {
      // Continuar mostrando el modal aunque ya estuviera iniciada
    }
  }
  misionModal.classList.remove('hidden');
});

btnAceptarMision.addEventListener('click', async () => {
  if (state.authenticated && state.alumnoId && state.activeMission && state.activeMission.progreso_estado !== 'COMPLETADA') {
    try {
      await apiRequest(
        `/api/infantil/alumnos/${encodeURIComponent(state.alumnoId)}/misiones/${encodeURIComponent(state.activeMission.id)}/completar`,
        { method: 'POST' }
      );
      await loadAlumnoAventura(state.alumnoId);
    } catch {
      // Ignorar si estaba en vista previa
    }
  }
  closeMisionModal();
});

btnCerrarMision.addEventListener('click', closeMisionModal);

misionModal.addEventListener('click', (event) => {
  if (event.target === misionModal) {
    closeMisionModal();
  }
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !misionModal.classList.contains('hidden')) {
    closeMisionModal();
  }
});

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
    state.authenticated = true;

    const urlParams = new URLSearchParams(window.location.search);
    const paramId = urlParams.get('alumnoId');
    const initial = hijos.find((h) => String(h.id) === String(paramId)) || hijos[0];

    if (hijos.length > 1) {
      kidsChildSelectorWrap.classList.remove('hidden');
      clearElement(kidsChildSelect);
      hijos.forEach((h) => {
        const opt = document.createElement('option');
        opt.value = String(h.id);
        const aulaTxt = h.aula_nombre ? ` · Aula ${h.aula_nombre}` : '';
        opt.textContent = `${h.nombres} ${h.apellidos}${aulaTxt}`;
        if (Number(h.id) === Number(initial.id)) {
          opt.selected = true;
        }
        kidsChildSelect.appendChild(opt);
      });
      kidsChildSelect.addEventListener('change', () => {
        loadAlumnoAventura(kidsChildSelect.value);
      });
    }

    await loadAlumnoAventura(initial.id);
  } catch {
    // Modo vista previa sin sesión representante activa
  }
})();
