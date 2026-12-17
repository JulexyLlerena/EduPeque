import { apiRequest } from '../api.js';
import { requireRoleSession } from '../auth-guard.js';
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
  aulas: [],
  casos: [],
  selectedCasoId: null,
  selectedCasoDetalle: null,
  selectedObservaciones: [],
  filterAulaId: '',
  filterEstado: '',
  searchText: '',
  historialPage: 1,
  reportePeriodo: ''
};

const deceFeedbackAlert = document.getElementById('deceFeedbackAlert');
const kpiCasosActivos = document.getElementById('kpiCasosActivos');
const kpiPendienteRevision = document.getElementById('kpiPendienteRevision');
const kpiEnAcompanamiento = document.getElementById('kpiEnAcompanamiento');
const filterAulaSelect = document.getElementById('filterAulaSelect');
const filterEstadoSelect = document.getElementById('filterEstadoSelect');
const searchCasoInput = document.getElementById('searchCasoInput');
const casosCountLabel = document.getElementById('casosCountLabel');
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
const casoCerradoNotice = document.getElementById('casoCerradoNotice');
const observacionForm = document.getElementById('observacionForm');
const notaInternaInput = document.getElementById('notaInternaInput');
const notaInternaError = document.getElementById('notaInternaError');
const proximoPasoInput = document.getElementById('proximoPasoInput');
const btnGuardarObservacion = document.getElementById('btnGuardarObservacion');
const casoHistorialResumen = document.getElementById('casoHistorialResumen');
const casoHistorialContainer = document.getElementById('casoHistorialContainer');
const casoHistorialPaginacion = document.getElementById('casoHistorialPaginacion');
const casoHistorialInfo = document.getElementById('casoHistorialInfo');
const casoHistorialPages = document.getElementById('casoHistorialPages');
const reportePeriodoSelect = document.getElementById('reportePeriodoSelect');
const reportesTableContainer = document.getElementById('reportesTableContainer');

function getBadgeClass(estado) {
  if (estado === 'PENDIENTE_REVISION') {
    return 'badge-yellow';
  }
  if (estado === 'EN_ACOMPANAMIENTO') {
    return 'badge-mint';
  }
  return 'badge-lavender';
}

function renderAulasAndPeriodFilters(aulas) {
  const currentAula = filterAulaSelect.value;
  clearElement(filterAulaSelect);

  const defaultOpt = document.createElement('option');
  defaultOpt.value = '';
  defaultOpt.textContent = 'Todas las aulas';
  filterAulaSelect.appendChild(defaultOpt);

  const periodos = new Set();
  aulas.forEach((aula) => {
    const opt = document.createElement('option');
    opt.value = String(aula.id);
    opt.textContent = `${aula.nombre} (${aula.nivel})`;
    if (currentAula && currentAula === String(aula.id)) {
      opt.selected = true;
    }
    filterAulaSelect.appendChild(opt);
    if (aula.periodo_lectivo) {
      periodos.add(aula.periodo_lectivo);
    }
  });

  const currentPeriodo = reportePeriodoSelect.value;
  clearElement(reportePeriodoSelect);
  const allPeriodsOpt = document.createElement('option');
  allPeriodsOpt.value = '';
  allPeriodsOpt.textContent = 'Todos los periodos';
  reportePeriodoSelect.appendChild(allPeriodsOpt);

  Array.from(periodos).sort().reverse().forEach((periodo) => {
    const opt = document.createElement('option');
    opt.value = periodo;
    opt.textContent = `Periodo ${periodo}`;
    if (currentPeriodo === periodo) {
      opt.selected = true;
    }
    reportePeriodoSelect.appendChild(opt);
  });
}

function renderKpis(kpis) {
  kpiCasosActivos.textContent = String(kpis.casosActivos || 0);
  kpiPendienteRevision.textContent = String(kpis.pendienteRevision || 0);
  kpiEnAcompanamiento.textContent = String(kpis.enAcompanamiento || 0);
}

function getFilteredCasos() {
  if (!state.searchText) {
    return state.casos;
  }
  const needle = state.searchText.toLowerCase();
  return state.casos.filter((caso) => {
    const fullName = `${caso.alumno_nombres} ${caso.alumno_apellidos}`.toLowerCase();
    const aula = String(caso.aula_nombre || '').toLowerCase();
    return fullName.includes(needle) || aula.includes(needle);
  });
}

function renderCasosList() {
  const visibleCasos = getFilteredCasos();
  casosCountLabel.textContent = `${visibleCasos.length} ${visibleCasos.length === 1 ? 'caso' : 'casos'}`;
  clearElement(casosListContainer);

  if (visibleCasos.length === 0) {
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

  visibleCasos.forEach((caso) => {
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
      state.historialPage = 1;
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

function updateEstadoSelectOptions(estadoActual) {
  Array.from(detalleEstadoSelect.options).forEach((opt) => {
    opt.disabled = estadoActual === 'CERRADO' && opt.value === 'PENDIENTE_REVISION';
  });
  detalleEstadoSelect.value = estadoActual;
}

function updateObservacionFormAvailability(estadoActual) {
  const isClosed = estadoActual === 'CERRADO';
  casoCerradoNotice.classList.toggle('hidden', !isClosed);
  notaInternaInput.disabled = isClosed;
  proximoPasoInput.disabled = isClosed;
  btnGuardarObservacion.disabled = isClosed;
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

  updateEstadoSelectOptions(caso.estado);
  updateObservacionFormAvailability(caso.estado);

  const puntajeLabel = caso.ultimo_puntaje ? `${caso.ultimo_puntaje} / 5` : '-';
  const catLabel = caso.ultima_categoria || 'Seguimiento';
  detalleUltimoMeta.textContent = `${catLabel} · Puntaje ${puntajeLabel}`;
  detalleUltimaObservacion.textContent =
    caso.ultima_observacion || 'Sin descripción registrada en el último reporte docente.';

  renderObservaciones(observaciones);
}

function renderHistorialCaso(data) {
  clearElement(casoHistorialContainer);
  clearElement(casoHistorialPages);

  const kpis = data?.kpis || {};
  const registros = data?.registros || {};
  const items = registros.items || [];

  casoHistorialResumen.textContent = `${kpis.registrosTotales || 0} reg. · Promedio ${Number(kpis.promedioPeriodo || 0).toFixed(1)} / 5`;

  if (items.length === 0) {
    casoHistorialPaginacion.classList.add('hidden');
    const emptyMsg = document.createElement('p');
    emptyMsg.className = 'text-secondary';
    emptyMsg.style.fontSize = '0.86rem';
    emptyMsg.style.marginBottom = '0';
    emptyMsg.textContent = 'Sin registros conductuales previos para este estudiante.';
    casoHistorialContainer.appendChild(emptyMsg);
    return;
  }

  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';

  const thead = document.createElement('thead');
  const headRow = document.createElement('tr');
  ['FECHA', 'CATEGORÍA', 'PUNTAJE', 'OBSERVACIÓN'].forEach((col) => {
    const th = document.createElement('th');
    th.textContent = col;
    headRow.appendChild(th);
  });
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  items.forEach((item) => {
    const tr = document.createElement('tr');
    const tdFecha = document.createElement('td');
    tdFecha.textContent = formatDateTimeEs(item.fecha_registro);

    const tdCat = document.createElement('td');
    tdCat.textContent = item.categoria_nombre || '-';

    const tdPun = document.createElement('td');
    tdPun.style.fontWeight = '700';
    tdPun.textContent = `${item.puntaje} / 5`;

    const tdObs = document.createElement('td');
    tdObs.textContent = item.observacion;

    tr.appendChild(tdFecha);
    tr.appendChild(tdCat);
    tr.appendChild(tdPun);
    tr.appendChild(tdObs);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  wrap.appendChild(table);
  casoHistorialContainer.appendChild(wrap);

  const totalPages = registros.totalPages || 1;
  const currentPage = registros.page || 1;
  if (totalPages <= 1) {
    casoHistorialPaginacion.classList.add('hidden');
    return;
  }

  casoHistorialPaginacion.classList.remove('hidden');
  casoHistorialInfo.textContent = `Página ${currentPage} de ${totalPages}`;

  for (let p = 1; p <= totalPages; p += 1) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `page-btn${p === currentPage ? ' active' : ''}`;
    btn.textContent = String(p);
    btn.addEventListener('click', () => {
      state.historialPage = p;
      loadCasoHistorial(state.selectedCasoId);
    });
    casoHistorialPages.appendChild(btn);
  }
}

async function loadCasoHistorial(casoId) {
  if (!casoId) {
    return;
  }
  try {
    const res = await apiRequest(
      `/api/dece/casos/${encodeURIComponent(casoId)}/historial?page=${encodeURIComponent(state.historialPage)}`
    );
    renderHistorialCaso(res.data);
  } catch {
    renderHistorialCaso({ kpis: {}, registros: { items: [] } });
  }
}

async function selectCaso(casoId) {
  hideBanner(deceFeedbackAlert);
  state.selectedCasoId = casoId;

  try {
    const res = await apiRequest(`/api/dece/casos/${encodeURIComponent(casoId)}`);
    state.selectedCasoDetalle = res.data.caso;
    state.selectedObservaciones = res.data.observaciones || [];
    renderCasosList();
    renderDetalleCaso(state.selectedCasoDetalle, state.selectedObservaciones);
    await loadCasoHistorial(casoId);
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
}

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

async function syncSelectedCasoAfterLoad() {
  const visibleCasos = getFilteredCasos();
  if (visibleCasos.length === 0) {
    state.selectedCasoId = null;
    renderDetalleCaso(null, []);
    return;
  }
  const stillVisible = visibleCasos.some((c) => c.id === state.selectedCasoId);
  const targetId = stillVisible ? state.selectedCasoId : visibleCasos[0].id;
  await selectCaso(targetId);
}

async function loadPanel() {
  hideBanner(deceFeedbackAlert);

  try {
    const res = await apiRequest(`/api/dece/panel${buildPanelQuery()}`);
    const data = res.data;

    state.aulas = data.aulas || [];
    state.casos = data.casos || [];

    renderAulasAndPeriodFilters(state.aulas);
    renderKpis(data.kpis || {});
    renderCasosList();
    await syncSelectedCasoAfterLoad();
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
}

function renderReportesTable(reportes) {
  clearElement(reportesTableContainer);

  if (!reportes || reportes.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    const h3 = document.createElement('h3');
    h3.textContent = 'Sin datos de reporte para el periodo seleccionado';
    const p = document.createElement('p');
    p.textContent = 'No existen aulas activas o seguimientos registrados en el filtro actual.';
    empty.appendChild(h3);
    empty.appendChild(p);
    reportesTableContainer.appendChild(empty);
    return;
  }

  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';

  const thead = document.createElement('thead');
  const headRow = document.createElement('tr');
  [
    'AULA',
    'NIVEL',
    'PERIODO',
    'TOTAL CASOS',
    'PENDIENTES',
    'EN ACOMPAÑAMIENTO',
    'CERRADOS',
    'PROMEDIO PUNTAJE'
  ].forEach((col) => {
    const th = document.createElement('th');
    th.textContent = col;
    headRow.appendChild(th);
  });
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  reportes.forEach((row) => {
    const tr = document.createElement('tr');
    const avg = row.promedio_puntaje !== null && row.promedio_puntaje !== undefined
      ? `${Number(row.promedio_puntaje).toFixed(1)} / 5`
      : '-';

    [
      row.aula_nombre,
      row.aula_nivel,
      row.periodo_lectivo,
      String(row.total_casos || 0),
      String(row.pendientes_revision || 0),
      String(row.en_acompanamiento || 0),
      String(row.cerrados || 0),
      avg
    ].forEach((val, idx) => {
      const td = document.createElement('td');
      if (idx === 0) {
        td.style.fontWeight = '700';
      }
      td.textContent = val;
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  wrap.appendChild(table);
  reportesTableContainer.appendChild(wrap);
}

async function loadReportes() {
  try {
    const query = state.reportePeriodo
      ? `?periodoLectivo=${encodeURIComponent(state.reportePeriodo)}`
      : '';
    const res = await apiRequest(`/api/dece/reportes${query}`);
    renderReportesTable(res.data?.reportes || []);
  } catch (error) {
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

searchCasoInput.addEventListener('input', () => {
  state.searchText = searchCasoInput.value.trim();
  renderCasosList();
});

reportePeriodoSelect.addEventListener('change', () => {
  state.reportePeriodo = reportePeriodoSelect.value;
  loadReportes();
});

detalleEstadoSelect.addEventListener('change', async () => {
  if (!state.selectedCasoId) {
    return;
  }
  hideBanner(deceFeedbackAlert);
  const nuevoEstado = detalleEstadoSelect.value;

  try {
    await apiRequest(`/api/dece/casos/${encodeURIComponent(state.selectedCasoId)}/estado`, {
      method: 'PATCH',
      body: JSON.stringify({ estado: nuevoEstado })
    });
    showBanner(deceFeedbackAlert, 'success', 'Estado del caso actualizado correctamente.');
    await Promise.all([loadPanel(), loadReportes()]);
  } catch (error) {
    if (state.selectedCasoDetalle) {
      detalleEstadoSelect.value = state.selectedCasoDetalle.estado;
    }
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

  try {
    await apiRequest(`/api/dece/casos/${encodeURIComponent(state.selectedCasoId)}/observaciones`, {
      method: 'POST',
      body: JSON.stringify({ notaInterna, proximoPaso })
    });
    observacionForm.reset();
    showBanner(deceFeedbackAlert, 'success', 'Observación interna registrada correctamente.');
    await Promise.all([loadPanel(), loadReportes()]);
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

(async () => {
  const user = await requireRoleSession({ allowedRoles: ['DECE'] });
  if (!user) {
    return;
  }
  const casoIdParam = Number(new URLSearchParams(window.location.search).get('casoId'));
  if (Number.isInteger(casoIdParam) && casoIdParam > 0) {
    state.selectedCasoId = casoIdParam;
  }
  await Promise.all([loadPanel(), loadReportes()]);
})();
