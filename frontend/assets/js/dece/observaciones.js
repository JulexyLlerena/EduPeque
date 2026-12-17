import { apiRequest } from '../api.js';
import { requireRoleSession } from '../auth-guard.js';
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

const state = {
  page: 1,
  pageSize: 8,
  totalPages: 1,
  total: 0,
  search: '',
  aulaId: '',
  estado: '',
  personalDeceId: '',
  fechaInicio: '',
  fechaFin: '',
  soloConProximoPaso: false,
  casosAbiertos: [],
  activeCasosSearch: '',
  catalogsLoaded: false
};

let searchDebounceTimer = null;

const el = {
  feedback: document.getElementById('deceFeedbackAlert'),
  kpiTotal: document.getElementById('kpiTotalObservaciones'),
  kpiProximoPaso: document.getElementById('kpiConProximoPaso'),
  kpiCasos: document.getElementById('kpiCasosConObs'),
  kpiUltimos7: document.getElementById('kpiUltimos7Dias'),
  activeCasosCountBadge: document.getElementById('activeCasosCountBadge'),
  activeCasosSearchInput: document.getElementById('activeCasosSearchInput'),
  activeCasosListContainer: document.getElementById('activeCasosListContainer'),
  quickObsForm: document.getElementById('quickObsForm'),
  quickCasoSelect: document.getElementById('quickCasoSelect'),
  quickCasoError: document.getElementById('quickCasoError'),
  quickProximoPasoInput: document.getElementById('quickProximoPasoInput'),
  quickNotaInternaInput: document.getElementById('quickNotaInternaInput'),
  quickNotaError: document.getElementById('quickNotaError'),
  btnGuardarQuickObs: document.getElementById('btnGuardarQuickObs'),
  filterSearchInput: document.getElementById('filterSearchInput'),
  filterAulaSelect: document.getElementById('filterAulaSelect'),
  filterEstadoSelect: document.getElementById('filterEstadoSelect'),
  filterOrientadorSelect: document.getElementById('filterOrientadorSelect'),
  filterFechaInicio: document.getElementById('filterFechaInicio'),
  filterFechaFin: document.getElementById('filterFechaFin'),
  filterSoloProximoPaso: document.getElementById('filterSoloProximoPaso'),
  btnLimpiarFiltros: document.getElementById('btnLimpiarFiltros'),
  obsCountLabel: document.getElementById('obsCountLabel'),
  feedContainer: document.getElementById('observacionesFeedContainer'),
  paginationBar: document.getElementById('paginationBar'),
  paginationInfo: document.getElementById('paginationInfo'),
  paginationPageLabel: document.getElementById('paginationPageLabel'),
  btnPrevPage: document.getElementById('btnPrevPage'),
  btnNextPage: document.getElementById('btnNextPage')
};

function getBadgeClass(estado) {
  if (estado === 'PENDIENTE_REVISION') {
    return 'badge-yellow';
  }
  if (estado === 'EN_ACOMPANAMIENTO') {
    return 'badge-mint';
  }
  return 'badge-neutral';
}

function setFieldError(errorElement, message) {
  if (!message) {
    errorElement.textContent = '';
    errorElement.classList.add('hidden');
    return;
  }
  errorElement.textContent = message;
  errorElement.classList.remove('hidden');
}

function buildQueryParams() {
  const params = new URLSearchParams();
  params.set('page', String(state.page));
  params.set('pageSize', String(state.pageSize));
  if (state.search) {
    params.set('search', state.search);
  }
  if (state.aulaId) {
    params.set('aulaId', state.aulaId);
  }
  if (state.estado) {
    params.set('estado', state.estado);
  }
  if (state.personalDeceId) {
    params.set('personalDeceId', state.personalDeceId);
  }
  if (state.fechaInicio) {
    params.set('fechaInicio', state.fechaInicio);
  }
  if (state.fechaFin) {
    params.set('fechaFin', state.fechaFin);
  }
  if (state.soloConProximoPaso) {
    params.set('soloConProximoPaso', 'true');
  }
  return params.toString();
}

function renderKpis(kpis) {
  el.kpiTotal.textContent = String(kpis?.totalObservaciones || 0);
  el.kpiProximoPaso.textContent = String(kpis?.conProximoPaso || 0);
  el.kpiCasos.textContent = String(kpis?.casosConObservaciones || 0);
  el.kpiUltimos7.textContent = String(kpis?.ultimos7Dias || 0);
}

function populateSelectOptions(selectEl, defaultLabel, items, formatLabel) {
  const currentValue = selectEl.value;
  clearElement(selectEl);
  const firstOpt = document.createElement('option');
  firstOpt.value = '';
  firstOpt.textContent = defaultLabel;
  selectEl.appendChild(firstOpt);

  items.forEach((item) => {
    const opt = document.createElement('option');
    opt.value = String(item.id);
    opt.textContent = formatLabel(item);
    selectEl.appendChild(opt);
  });

  if (currentValue) {
    selectEl.value = currentValue;
  }
}

function createActiveCaseItem(caso) {
  const row = document.createElement('div');
  row.className = 'dece-active-case-item';

  const info = document.createElement('div');
  info.style.minWidth = '0';

  const nameRow = document.createElement('div');
  nameRow.style.display = 'flex';
  nameRow.style.alignItems = 'center';
  nameRow.style.gap = '8px';
  nameRow.style.flexWrap = 'wrap';

  const nameEl = document.createElement('strong');
  nameEl.textContent = `${caso.alumno_nombres} ${caso.alumno_apellidos}`;

  const badge = document.createElement('span');
  badge.className = `badge ${getBadgeClass(caso.estado)}`;
  badge.textContent = ESTADO_LABELS[caso.estado] || caso.estado;

  nameRow.appendChild(nameEl);
  nameRow.appendChild(badge);

  const metaEl = document.createElement('div');
  metaEl.className = 'text-secondary';
  metaEl.style.fontSize = '0.8rem';
  const aulaText = caso.aula_nombre ? `${caso.aula_nombre} (${caso.aula_nivel})` : 'Sin aula';
  metaEl.textContent = `Caso #${caso.id} · ${aulaText}`;

  info.appendChild(nameRow);
  info.appendChild(metaEl);

  const actions = document.createElement('div');
  actions.className = 'dece-active-case-actions';

  const btnSelect = document.createElement('button');
  btnSelect.type = 'button';
  btnSelect.className = 'btn btn-primary btn-sm';
  btnSelect.textContent = 'Anotar';
  btnSelect.addEventListener('click', () => {
    el.quickCasoSelect.value = String(caso.id);
    setFieldError(el.quickCasoError, '');
    el.quickNotaInternaInput.focus();
  });

  const linkCase = document.createElement('a');
  linkCase.href = resolvePath(`/pages/dece/seguimiento.html?casoId=${caso.id}`);
  linkCase.className = 'btn btn-secondary btn-sm';
  linkCase.textContent = 'Ver';

  actions.appendChild(btnSelect);
  actions.appendChild(linkCase);

  row.appendChild(info);
  row.appendChild(actions);
  return row;
}

function renderActiveCasosList() {
  const query = state.activeCasosSearch.toLowerCase();
  const filtered = state.casosAbiertos.filter((caso) => {
    if (!query) {
      return true;
    }
    const text = `${caso.alumno_nombres} ${caso.alumno_apellidos} ${caso.aula_nombre || ''} ${caso.estado}`.toLowerCase();
    return text.includes(query);
  });

  const totalActivos = state.casosAbiertos.length;
  el.activeCasosCountBadge.textContent = `${totalActivos} ${totalActivos === 1 ? 'activo' : 'activos'}`;
  clearElement(el.activeCasosListContainer);

  if (filtered.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'text-secondary';
    empty.style.padding = '12px 4px';
    empty.style.fontSize = '0.88rem';
    empty.textContent = totalActivos === 0
      ? 'No hay casos activos en este momento.'
      : 'Ningún caso activo coincide con la búsqueda.';
    el.activeCasosListContainer.appendChild(empty);
    return;
  }

  filtered.forEach((caso) => {
    el.activeCasosListContainer.appendChild(createActiveCaseItem(caso));
  });
}

function populateCatalogs(data) {
  state.casosAbiertos = data.casosAbiertos || [];
  populateSelectOptions(
    el.filterAulaSelect,
    'Todas las aulas',
    data.aulas || [],
    (aula) => `${aula.nombre} (${aula.nivel})`
  );
  populateSelectOptions(
    el.filterOrientadorSelect,
    'Todo el equipo DECE',
    data.orientadores || [],
    (orientador) => `${orientador.nombre_completo} · ${orientador.cargo}`
  );
  populateSelectOptions(
    el.quickCasoSelect,
    'Selecciona un caso abierto...',
    state.casosAbiertos,
    (caso) => {
      const estadoTxt = ESTADO_LABELS[caso.estado] || caso.estado;
      const aulaTxt = caso.aula_nombre || 'Sin aula';
      return `#${caso.id} · ${caso.alumno_nombres} ${caso.alumno_apellidos} (${aulaTxt}) · ${estadoTxt}`;
    }
  );
  renderActiveCasosList();
}

function createObsCardHeader(item) {
  const header = document.createElement('div');
  header.className = 'dece-obs-card-header';

  const student = document.createElement('div');
  student.className = 'dece-obs-student';

  const img = document.createElement('img');
  img.src = getAvatarPath(item.avatar_codigo);
  img.alt = `${item.alumno_nombres} ${item.alumno_apellidos}`;
  img.className = 'avatar-sm';

  const titleWrap = document.createElement('div');
  const nameEl = document.createElement('div');
  nameEl.style.fontWeight = '800';
  nameEl.textContent = `${item.alumno_nombres} ${item.alumno_apellidos}`;

  const aulaEl = document.createElement('div');
  aulaEl.className = 'dece-obs-meta';
  const aulaText = item.aula_nombre ? `${item.aula_nombre} (${item.aula_nivel})` : 'Sin aula asignada';
  aulaEl.textContent = `${aulaText} · Caso #${item.seguimiento_id}`;

  titleWrap.appendChild(nameEl);
  titleWrap.appendChild(aulaEl);
  student.appendChild(img);
  student.appendChild(titleWrap);

  const badge = document.createElement('span');
  badge.className = `badge ${getBadgeClass(item.caso_estado)}`;
  badge.textContent = ESTADO_LABELS[item.caso_estado] || item.caso_estado;

  header.appendChild(student);
  header.appendChild(badge);
  return header;
}

function createObsCardFooter(item) {
  const footer = document.createElement('div');
  footer.className = 'dece-obs-card-footer';

  const authorInfo = document.createElement('span');
  authorInfo.textContent = `${item.autor_nombre} (${item.autor_cargo}) · ${formatDateTimeEs(item.fecha_observacion)}`;

  const caseLink = document.createElement('a');
  caseLink.href = resolvePath(`/pages/dece/seguimiento.html?casoId=${item.seguimiento_id}`);
  caseLink.className = 'btn btn-secondary btn-sm';
  caseLink.textContent = 'Abrir caso en seguimiento';

  footer.appendChild(authorInfo);
  footer.appendChild(caseLink);
  return footer;
}

function createObsCard(item) {
  const card = document.createElement('article');
  card.className = 'dece-obs-card';
  card.appendChild(createObsCardHeader(item));

  const note = document.createElement('p');
  note.className = 'dece-obs-note';
  note.textContent = item.nota_interna;
  card.appendChild(note);

  if (item.proximo_paso) {
    const nextBox = document.createElement('div');
    nextBox.className = 'dece-obs-next-step';
    const strong = document.createElement('strong');
    strong.textContent = 'Próximo paso: ';
    const text = document.createElement('span');
    text.textContent = item.proximo_paso;
    nextBox.appendChild(strong);
    nextBox.appendChild(text);
    card.appendChild(nextBox);
  }

  card.appendChild(createObsCardFooter(item));
  return card;
}

function renderFeed(observaciones) {
  const items = observaciones?.items || [];
  state.total = observaciones?.total || 0;
  state.page = observaciones?.page || 1;
  state.totalPages = observaciones?.totalPages || 1;

  const plural = state.total === 1 ? 'observación encontrada' : 'observaciones encontradas';
  el.obsCountLabel.textContent = `${state.total} ${plural}`;

  clearElement(el.feedContainer);
  if (items.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'card text-secondary';
    empty.style.textAlign = 'center';
    empty.textContent = 'No existen observaciones DECE que coincidan con los filtros seleccionados.';
    el.feedContainer.appendChild(empty);
    el.paginationBar.classList.add('hidden');
    return;
  }

  items.forEach((item) => {
    el.feedContainer.appendChild(createObsCard(item));
  });

  el.paginationBar.classList.remove('hidden');
  el.paginationInfo.textContent = `Mostrando ${items.length} de ${state.total} registros`;
  el.paginationPageLabel.textContent = `Página ${state.page} de ${state.totalPages}`;
  el.btnPrevPage.disabled = state.page <= 1;
  el.btnNextPage.disabled = state.page >= state.totalPages;
}

async function loadObservaciones(reloadCatalogs = false) {
  hideBanner(el.feedback);
  try {
    const query = buildQueryParams();
    const res = await apiRequest(`/api/dece/observaciones?${query}`);
    const data = res.data || {};
    renderKpis(data.kpis);
    if (!state.catalogsLoaded || reloadCatalogs) {
      populateCatalogs(data);
      state.catalogsLoaded = true;
    }
    renderFeed(data.observaciones);
  } catch (error) {
    showBanner(el.feedback, 'error', error.message || 'No se pudo cargar el panel de observaciones DECE.');
  }
}

async function handleQuickObsSubmit(event) {
  event.preventDefault();
  hideBanner(el.feedback);
  setFieldError(el.quickCasoError, '');
  setFieldError(el.quickNotaError, '');

  const seguimientoId = Number(el.quickCasoSelect.value);
  const notaInterna = el.quickNotaInternaInput.value.trim();
  const proximoPaso = el.quickProximoPasoInput.value.trim();

  let hasError = false;
  if (!Number.isInteger(seguimientoId) || seguimientoId <= 0) {
    setFieldError(el.quickCasoError, 'Selecciona un caso activo para registrar la observación.');
    hasError = true;
  }
  if (notaInterna.length < 5) {
    setFieldError(el.quickNotaError, 'La nota interna confidencial debe tener al menos 5 caracteres.');
    hasError = true;
  }
  if (hasError) {
    return;
  }

  el.btnGuardarQuickObs.disabled = true;
  try {
    await apiRequest(`/api/dece/casos/${seguimientoId}/observaciones`, {
      method: 'POST',
      body: JSON.stringify({ notaInterna, proximoPaso })
    });
    el.quickNotaInternaInput.value = '';
    el.quickProximoPasoInput.value = '';
    state.page = 1;
    await loadObservaciones(true);
    showBanner(el.feedback, 'success', 'Observación confidencial registrada en el historial del caso.');
  } catch (error) {
    showBanner(el.feedback, 'error', error.message || 'No se pudo guardar la observación.');
  } finally {
    el.btnGuardarQuickObs.disabled = false;
  }
}

function resetFilters() {
  state.search = '';
  state.aulaId = '';
  state.estado = '';
  state.personalDeceId = '';
  state.fechaInicio = '';
  state.fechaFin = '';
  state.soloConProximoPaso = false;
  state.page = 1;

  el.filterSearchInput.value = '';
  el.filterAulaSelect.value = '';
  el.filterEstadoSelect.value = '';
  el.filterOrientadorSelect.value = '';
  el.filterFechaInicio.value = '';
  el.filterFechaFin.value = '';
  el.filterSoloProximoPaso.checked = false;
  loadObservaciones();
}

function bindEvents() {
  el.activeCasosSearchInput.addEventListener('input', () => {
    state.activeCasosSearch = el.activeCasosSearchInput.value.trim();
    renderActiveCasosList();
  });

  el.quickObsForm.addEventListener('submit', handleQuickObsSubmit);

  el.filterSearchInput.addEventListener('input', () => {
    clearTimeout(searchDebounceTimer);
    searchDebounceTimer = setTimeout(() => {
      state.search = el.filterSearchInput.value.trim();
      state.page = 1;
      loadObservaciones();
    }, 300);
  });

  el.filterAulaSelect.addEventListener('change', () => {
    state.aulaId = el.filterAulaSelect.value;
    state.page = 1;
    loadObservaciones();
  });

  el.filterEstadoSelect.addEventListener('change', () => {
    state.estado = el.filterEstadoSelect.value;
    state.page = 1;
    loadObservaciones();
  });

  el.filterOrientadorSelect.addEventListener('change', () => {
    state.personalDeceId = el.filterOrientadorSelect.value;
    state.page = 1;
    loadObservaciones();
  });

  el.filterFechaInicio.addEventListener('change', () => {
    state.fechaInicio = el.filterFechaInicio.value;
    state.page = 1;
    loadObservaciones();
  });

  el.filterFechaFin.addEventListener('change', () => {
    state.fechaFin = el.filterFechaFin.value;
    state.page = 1;
    loadObservaciones();
  });

  el.filterSoloProximoPaso.addEventListener('change', () => {
    state.soloConProximoPaso = el.filterSoloProximoPaso.checked;
    state.page = 1;
    loadObservaciones();
  });

  el.btnLimpiarFiltros.addEventListener('click', resetFilters);

  el.btnPrevPage.addEventListener('click', () => {
    if (state.page > 1) {
      state.page -= 1;
      loadObservaciones();
    }
  });

  el.btnNextPage.addEventListener('click', () => {
    if (state.page < state.totalPages) {
      state.page += 1;
      loadObservaciones();
    }
  });
}

(async () => {
  const user = await requireRoleSession({ allowedRoles: ['DECE'] });
  if (!user) {
    return;
  }
  bindEvents();
  await loadObservaciones(true);
})();
