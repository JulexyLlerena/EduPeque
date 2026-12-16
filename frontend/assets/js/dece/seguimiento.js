import { apiRequest } from '../api.js';
import { resolvePath } from '../config.js';
import {
  clearElement,
  formatDateTimeEs,
  getAvatarPath,
  hideBanner,
  showBanner
} from '../ui.js';

const ESTADO_LABELS = {
  PENDIENTE_REVISION: 'Pendiente de revisión',
  EN_ACOMPANAMIENTO: 'En acompañamiento',
  CERRADO: 'Cerrado'
};

const PREVIEW_AULAS = [
  { id: 1, nombre: 'Aula Girasoles', nivel: 'Inicial 2' },
  { id: 2, nombre: 'Aula Mariposas', nivel: 'Inicial 1' }
];

const PREVIEW_CASOS = [
  {
    id: 1,
    alumno_id: 1,
    alumno_nombres: 'Mateo',
    alumno_apellidos: 'Mendoza',
    alumno_edad: 4,
    avatar_codigo: 'menta',
    aula_id: 1,
    aula_nombre: 'Aula Girasoles',
    aula_nivel: 'Inicial 2',
    estado: 'EN_ACOMPANAMIENTO',
    total_registros_marcados: 2,
    ultimo_registro_fecha: '2026-12-10T15:30:00Z',
    ultimo_puntaje: 2,
    ultima_categoria: 'Convivencia',
    ultima_observacion: 'Requirió acompañamiento para compartir materiales durante la actividad grupal.',
    docente_nombre: 'Ana Torres',
    observaciones: [
      {
        id: 101,
        autor_nombre: 'Equipo DECE',
        cargo: 'Orientación y Bienestar',
        fecha_observacion: '2026-12-11T14:15:00Z',
        nota_interna: 'Se realizó observación en aula durante el juego libre. Responde bien a acuerdos visuales.',
        proximo_paso: 'Reforzar rutinas de espera de turno con la docente.'
      }
    ]
  },
  {
    id: 2,
    alumno_id: 2,
    alumno_nombres: 'Sofía',
    alumno_apellidos: 'Paredes',
    alumno_edad: 3,
    avatar_codigo: 'violeta',
    aula_id: 2,
    aula_nombre: 'Aula Mariposas',
    aula_nivel: 'Inicial 1',
    estado: 'PENDIENTE_REVISION',
    total_registros_marcados: 1,
    ultimo_registro_fecha: '2026-12-12T16:10:00Z',
    ultimo_puntaje: 2,
    ultima_categoria: 'Emociones',
    ultima_observacion: 'Mostró frustración al cambiar de actividad; se calmó con respiración guiada.',
    docente_nombre: 'Camila Ruiz',
    observaciones: []
  }
];

const state = {
  previewMode: false,
  aulas: [],
  casos: [],
  selectedCasoId: null,
  selectedCasoDetalle: null,
  selectedObservaciones: [],
  filterAulaId: '',
  filterEstado: ''
};

const deceModeBanner = document.getElementById('deceModeBanner');
const deceFeedbackAlert = document.getElementById('deceFeedbackAlert');
const topbarUserLabel = document.getElementById('topbarUserLabel');
const kpiCasosActivos = document.getElementById('kpiCasosActivos');
const kpiPendienteRevision = document.getElementById('kpiPendienteRevision');
const kpiEnAcompanamiento = document.getElementById('kpiEnAcompanamiento');
const filterAulaSelect = document.getElementById('filterAulaSelect');
const filterEstadoSelect = document.getElementById('filterEstadoSelect');
const casosListContainer = document.getElementById('casosListContainer');
const casoDetalleEmpty = document.getElementById('casoDetalleEmpty');
const casoDetalleContent = document.getElementById('casoDetalleContent');
const detalleAvatar = document.getElementById('detalleAvatar');
const detalleNombre = document.getElementById('detalleNombre');
const detalleMeta = document.getElementById('detalleMeta');
const detalleEstadoSelect = document.getElementById('detalleEstadoSelect');
const detalleUltimoMeta = document.getElementById('detalleUltimoMeta');
const detalleUltimaObservacion = document.getElementById('detalleUltimaObservacion');
const observacionesTimeline = document.getElementById('observacionesTimeline');
const observacionForm = document.getElementById('observacionForm');
const notaInternaInput = document.getElementById('notaInternaInput');
const notaInternaError = document.getElementById('notaInternaError');
const proximoPasoInput = document.getElementById('proximoPasoInput');

function getBadgeClass(estado) {
  if (estado === 'PENDIENTE_REVISION') {
    return 'badge-yellow';
  }
  if (estado === 'EN_ACOMPANAMIENTO') {
    return 'badge-mint';
  }
  return 'badge-lavender';
}

function renderAulasFilter(aulas) {
  const currentValue = filterAulaSelect.value;
  clearElement(filterAulaSelect);

  const defaultOpt = document.createElement('option');
  defaultOpt.value = '';
  defaultOpt.textContent = 'Todas las aulas';
  filterAulaSelect.appendChild(defaultOpt);

  aulas.forEach((aula) => {
    const opt = document.createElement('option');
    opt.value = String(aula.id);
    opt.textContent = `${aula.nombre} (${aula.nivel})`;
    if (currentValue && currentValue === String(aula.id)) {
      opt.selected = true;
    }
    filterAulaSelect.appendChild(opt);
  });
}

function renderKpis(kpis) {
  kpiCasosActivos.textContent = String(kpis.casosActivos || 0);
  kpiPendienteRevision.textContent = String(kpis.pendienteRevision || 0);
  kpiEnAcompanamiento.textContent = String(kpis.enAcompanamiento || 0);
}

function computePreviewKpis(casos) {
  const pendienteRevision = casos.filter((c) => c.estado === 'PENDIENTE_REVISION').length;
  const enAcompanamiento = casos.filter((c) => c.estado === 'EN_ACOMPANAMIENTO').length;
  return {
    casosActivos: pendienteRevision + enAcompanamiento,
    pendienteRevision,
    enAcompanamiento
  };
}

function renderCasosList(casos) {
  clearElement(casosListContainer);

  if (!casos || casos.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    const h3 = document.createElement('h3');
    h3.textContent = 'Sin casos derivados para los filtros actuales';
    const p = document.createElement('p');
    p.textContent = 'Cuando un docente marque un registro para seguimiento del DECE, aparecerá aquí.';
    empty.appendChild(h3);
    empty.appendChild(p);
    casosListContainer.appendChild(empty);
    return;
  }

  const list = document.createElement('div');
  list.className = 'dece-cases-list';

  casos.forEach((caso) => {
    const card = document.createElement('article');
    const isActive = state.selectedCasoId === caso.id;
    card.className = `dece-case-card${isActive ? ' active' : ''}`;

    const top = document.createElement('div');
    top.className = 'dece-case-top';

    const titleWrap = document.createElement('div');
    const nameEl = document.createElement('div');
    nameEl.style.fontWeight = '800';
    nameEl.textContent = `${caso.alumno_nombres} ${caso.alumno_apellidos}`;

    const aulaEl = document.createElement('div');
    aulaEl.className = 'text-secondary';
    aulaEl.style.fontSize = '0.82rem';
    aulaEl.textContent = `${caso.aula_nombre || 'Sin aula'} · ${caso.total_registros_marcados || 0} registro(s) marcado(s)`;

    titleWrap.appendChild(nameEl);
    titleWrap.appendChild(aulaEl);

    const badge = document.createElement('span');
    badge.className = `badge ${getBadgeClass(caso.estado)}`;
    badge.textContent = ESTADO_LABELS[caso.estado] || caso.estado;

    top.appendChild(titleWrap);
    top.appendChild(badge);

    const bottom = document.createElement('div');
    bottom.className = 'dece-case-bottom';

    const dateEl = document.createElement('span');
    dateEl.className = 'text-secondary';
    dateEl.textContent = `Último: ${formatDateTimeEs(caso.ultimo_registro_fecha || caso.fecha_actualizacion)}`;

    const actionBtn = document.createElement('button');
    actionBtn.type = 'button';
    actionBtn.className = 'btn btn-lavender btn-sm';
    actionBtn.textContent = 'Consultar caso →';
    actionBtn.addEventListener('click', () => {
      selectCaso(caso.id);
    });

    bottom.appendChild(dateEl);
    bottom.appendChild(actionBtn);

    card.appendChild(top);
    card.appendChild(bottom);
    list.appendChild(card);
  });

  casosListContainer.appendChild(list);
}

function renderObservaciones(observaciones) {
  clearElement(observacionesTimeline);

  if (!observaciones || observaciones.length === 0) {
    const emptyNote = document.createElement('p');
    emptyNote.className = 'text-secondary';
    emptyNote.style.fontSize = '0.86rem';
    emptyNote.style.marginBottom = '0';
    emptyNote.textContent = 'Aún no hay observaciones internas registradas para este caso.';
    observacionesTimeline.appendChild(emptyNote);
    return;
  }

  observaciones.forEach((obs) => {
    const item = document.createElement('div');
    item.className = 'dece-obs-item';

    const meta = document.createElement('div');
    meta.className = 'dece-obs-meta';

    const author = document.createElement('span');
    author.textContent = `${obs.autor_nombre || 'Equipo DECE'}${obs.cargo ? ` · ${obs.cargo}` : ''}`;

    const date = document.createElement('span');
    date.textContent = formatDateTimeEs(obs.fecha_observacion);

    meta.appendChild(author);
    meta.appendChild(date);

    const text = document.createElement('p');
    text.style.marginBottom = '0';
    text.style.fontSize = '0.88rem';
    text.textContent = obs.nota_interna;

    item.appendChild(meta);
    item.appendChild(text);

    if (obs.proximo_paso) {
      const nextStep = document.createElement('div');
      nextStep.className = 'dece-obs-next';
      nextStep.textContent = `Próximo paso: ${obs.proximo_paso}`;
      item.appendChild(nextStep);
    }

    observacionesTimeline.appendChild(item);
  });
}

function renderDetalleCaso(caso, observaciones) {
  if (!caso) {
    casoDetalleEmpty.classList.remove('hidden');
    casoDetalleContent.classList.add('hidden');
    return;
  }

  casoDetalleEmpty.classList.add('hidden');
  casoDetalleContent.classList.remove('hidden');

  detalleAvatar.src = getAvatarPath(caso.avatar_codigo);
  detalleNombre.textContent = `${caso.alumno_nombres} ${caso.alumno_apellidos}`;
  const edadLabel = caso.alumno_edad !== undefined && caso.alumno_edad !== null ? `${caso.alumno_edad} años · ` : '';
  detalleMeta.textContent = `${edadLabel}${caso.aula_nombre || 'Sin aula'} · Docente: ${caso.docente_nombre || 'Por asignar'}`;
  detalleEstadoSelect.value = caso.estado;

  const puntajeLabel = caso.ultimo_puntaje ? `${caso.ultimo_puntaje} / 5` : '-';
  const catLabel = caso.ultima_categoria || 'Seguimiento';
  detalleUltimoMeta.textContent = `${catLabel} · Puntaje ${puntajeLabel}`;
  detalleUltimaObservacion.textContent =
    caso.ultima_observacion || 'Sin descripción registrada en el último reporte docente.';

  renderObservaciones(observaciones);
}

async function selectCaso(casoId) {
  hideBanner(deceFeedbackAlert);
  state.selectedCasoId = casoId;

  if (state.previewMode) {
    const found = PREVIEW_CASOS.find((item) => item.id === casoId) || null;
    state.selectedCasoDetalle = found;
    state.selectedObservaciones = found ? found.observaciones : [];
    renderCasosList(state.casos);
    renderDetalleCaso(state.selectedCasoDetalle, state.selectedObservaciones);
    return;
  }

  try {
    const res = await apiRequest(`/api/dece/casos/${encodeURIComponent(casoId)}`);
    state.selectedCasoDetalle = res.data.caso;
    state.selectedObservaciones = res.data.observaciones || [];
    renderCasosList(state.casos);
    renderDetalleCaso(state.selectedCasoDetalle, state.selectedObservaciones);
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
}

function applyPreviewFilters() {
  const filtered = PREVIEW_CASOS.filter((item) => {
    const matchesAula = !state.filterAulaId || String(item.aula_id) === state.filterAulaId;
    const matchesEstado = !state.filterEstado || item.estado === state.filterEstado;
    return matchesAula && matchesEstado;
  });

  state.aulas = PREVIEW_AULAS;
  state.casos = filtered;

  renderAulasFilter(state.aulas);
  renderKpis(computePreviewKpis(PREVIEW_CASOS));

  const activeExists = filtered.some((item) => item.id === state.selectedCasoId);
  if (!activeExists) {
    state.selectedCasoId = filtered.length > 0 ? filtered[0].id : null;
  }
  const current = filtered.find((item) => item.id === state.selectedCasoId) || null;
  state.selectedCasoDetalle = current;
  state.selectedObservaciones = current ? current.observaciones : [];

  renderCasosList(state.casos);
  renderDetalleCaso(state.selectedCasoDetalle, state.selectedObservaciones);
}

const PREVIEW_FALLBACK_STATUSES = new Set([0, 401, 403, 404, 503]);

function buildPanelQuery() {
  const params = new URLSearchParams();
  if (state.filterAulaId) {
    params.set('aulaId', state.filterAulaId);
  }
  if (state.filterEstado) {
    params.set('estado', state.filterEstado);
  }
  const query = params.toString();
  return query ? `?${query}` : '';
}

function enablePreviewMode() {
  state.previewMode = true;
  topbarUserLabel.textContent = 'Equipo DECE · Vista previa (Avance)';
  showBanner(
    deceModeBanner,
    'info',
    'Avance del Módulo DECE en modo vista previa: el endpoint /api/dece y el acceso DECE aún están pendientes de integración general. Puedes probar filtros, cambio de estado y bitácora interna.'
  );
  applyPreviewFilters();
}

async function syncSelectedCasoAfterLoad() {
  if (state.casos.length === 0) {
    state.selectedCasoId = null;
    renderDetalleCaso(null, []);
    return;
  }
  const stillVisible = state.casos.some((c) => c.id === state.selectedCasoId);
  const targetId = stillVisible ? state.selectedCasoId : state.casos[0].id;
  await selectCaso(targetId);
}

async function loadPanel() {
  hideBanner(deceFeedbackAlert);

  if (state.previewMode) {
    applyPreviewFilters();
    return;
  }

  try {
    const res = await apiRequest(`/api/dece/panel${buildPanelQuery()}`);
    const data = res.data;

    state.aulas = data.aulas || [];
    state.casos = data.casos || [];

    renderAulasFilter(state.aulas);
    renderKpis(data.kpis || {});
    renderCasosList(state.casos);
    await syncSelectedCasoAfterLoad();
  } catch (error) {
    if (PREVIEW_FALLBACK_STATUSES.has(error.status)) {
      enablePreviewMode();
      return;
    }
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
}

filterAulaSelect.addEventListener('change', () => {
  state.filterAulaId = filterAulaSelect.value;
  loadPanel();
});

filterEstadoSelect.addEventListener('change', () => {
  state.filterEstado = filterEstadoSelect.value;
  loadPanel();
});

detalleEstadoSelect.addEventListener('change', async () => {
  if (!state.selectedCasoId) {
    return;
  }
  hideBanner(deceFeedbackAlert);
  const nuevoEstado = detalleEstadoSelect.value;

  if (state.previewMode) {
    const target = PREVIEW_CASOS.find((item) => item.id === state.selectedCasoId);
    if (target) {
      target.estado = nuevoEstado;
    }
    applyPreviewFilters();
    showBanner(deceFeedbackAlert, 'success', 'Estado actualizado en la vista previa del avance.');
    return;
  }

  try {
    await apiRequest(`/api/dece/casos/${encodeURIComponent(state.selectedCasoId)}/estado`, {
      method: 'PATCH',
      body: JSON.stringify({ estado: nuevoEstado })
    });
    showBanner(deceFeedbackAlert, 'success', 'Estado del caso actualizado correctamente.');
    await loadPanel();
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
});

observacionForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(deceFeedbackAlert);

  if (!state.selectedCasoId) {
    return;
  }

  const notaInterna = notaInternaInput.value.trim();
  const proximoPaso = proximoPasoInput.value.trim();

  if (notaInterna.length < 5) {
    notaInternaError.classList.remove('hidden');
    notaInternaInput.classList.add('is-invalid');
    return;
  }

  notaInternaError.classList.add('hidden');
  notaInternaInput.classList.remove('is-invalid');

  if (state.previewMode) {
    const target = PREVIEW_CASOS.find((item) => item.id === state.selectedCasoId);
    if (target) {
      target.observaciones.unshift({
        id: Date.now(),
        autor_nombre: 'Equipo DECE',
        cargo: 'Orientación (Vista previa)',
        fecha_observacion: new Date().toISOString(),
        nota_interna: notaInterna,
        proximo_paso: proximoPaso || null
      });
    }
    observacionForm.reset();
    renderObservaciones(target ? target.observaciones : []);
    showBanner(deceFeedbackAlert, 'success', 'Observación interna agregada en la vista previa.');
    return;
  }

  try {
    await apiRequest(`/api/dece/casos/${encodeURIComponent(state.selectedCasoId)}/observaciones`, {
      method: 'POST',
      body: JSON.stringify({ notaInterna, proximoPaso })
    });
    observacionForm.reset();
    showBanner(deceFeedbackAlert, 'success', 'Observación interna registrada correctamente.');
    await selectCaso(state.selectedCasoId);
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
});

notaInternaInput.addEventListener('input', () => {
  if (notaInternaInput.value.trim().length >= 5) {
    notaInternaError.classList.add('hidden');
    notaInternaInput.classList.remove('is-invalid');
  }
});

async function initDeceSession() {
  const btnSalirDece = document.getElementById('btnSalirDece');
  if (btnSalirDece) {
    btnSalirDece.addEventListener('click', async (event) => {
      event.preventDefault();
      try {
        await apiRequest('/api/auth/logout', { method: 'POST' });
      } catch {
        // Redirigir incluso si no había sesión activa
      }
      window.location.href = resolvePath('/index.html');
    });
  }

  try {
    const meRes = await apiRequest('/api/auth/me');
    const user = meRes?.data?.user;
    if (user && user.rol === 'DECE') {
      topbarUserLabel.textContent = `${user.nombres} ${user.apellidos} · Equipo DECE`;
      hideBanner(deceModeBanner);
      const stageBadge = document.getElementById('deceStageBadge');
      if (stageBadge) {
        stageBadge.textContent = 'Conectado';
      }
      return true;
    }
  } catch {
    // Sin sesión activa: loadPanel activará modo vista previa si el backend responde 401/403
  }
  return false;
}

(async () => {
  const authenticated = await initDeceSession();
  if (!authenticated) {
    showBanner(
      deceModeBanner,
      'info',
      'Módulo DECE: conectado a /api/dece con sesión DECE activa.'
    );
  }
  await loadPanel();
})();
