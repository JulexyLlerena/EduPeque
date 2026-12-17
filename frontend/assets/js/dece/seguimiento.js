import { apiRequest } from '../api.js';
import { resolvePath } from '../config.js';
import { openSelectorModal } from '../selector-modal.js';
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
  { id: 1, nombre: '303', nivel: 'Educación Inicial', curso: 'Inicial 1', paralelo: 'A', periodo_lectivo: '2026-2027' },
  { id: 2, nombre: '305', nivel: 'Educación Inicial', curso: 'Inicial 2', paralelo: 'A', periodo_lectivo: '2026-2027' }
];

const PREVIEW_CASOS = [
  {
    id: 1,
    alumno_id: 1,
    alumno_nombres: 'Mateo',
    alumno_apellidos: 'Mendoza',
    alumno_cedula: '1205000001',
    alumno_edad: 4,
    avatar_codigo: 'menta',
    aula_id: 2,
    aula_nombre: '305',
    aula_nivel: 'Educación Inicial',
    aula_curso: 'Inicial 2',
    aula_paralelo: 'A',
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
    alumno_cedula: '1205000002',
    alumno_edad: 3,
    avatar_codigo: 'violeta',
    aula_id: 1,
    aula_nombre: '303',
    aula_nivel: 'Educación Inicial',
    aula_curso: 'Inicial 1',
    aula_paralelo: 'A',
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
  pagination: { total: 0, page: 1, pageSize: 10, totalPages: 1 },
  selectedCasoId: null,
  selectedCasoDetalle: null,
  selectedObservaciones: [],
  search: '',
  filterCurso: '',
  filterParalelo: '',
  filterAulaId: '',
  filterEstado: '',
  page: 1,
  reportePeriodo: ''
};

const deceModeBanner = document.getElementById('deceModeBanner');
const deceFeedbackAlert = document.getElementById('deceFeedbackAlert');
const topbarUserLabel = document.getElementById('topbarUserLabel');
const kpiCasosActivos = document.getElementById('kpiCasosActivos');
const kpiPendienteRevision = document.getElementById('kpiPendienteRevision');
const kpiEnAcompanamiento = document.getElementById('kpiEnAcompanamiento');
const deceSearchInput = document.getElementById('deceSearchInput');
const filterCursoSelect = document.getElementById('filterCursoSelect');
const filterParaleloSelect = document.getElementById('filterParaleloSelect');
const filterAulaSelect = document.getElementById('filterAulaSelect');
const btnPickDeceAula = document.getElementById('btnPickDeceAula');
const filterEstadoSelect = document.getElementById('filterEstadoSelect');
const casosListContainer = document.getElementById('casosListContainer');
const decePaginationBar = document.getElementById('decePaginationBar');
const decePaginationInfo = document.getElementById('decePaginationInfo');
const decePaginationPages = document.getElementById('decePaginationPages');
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
const reportePeriodoSelect = document.getElementById('reportePeriodoSelect');
const deceReportesContainer = document.getElementById('deceReportesContainer');

function getBadgeClass(estado) {
  if (estado === 'PENDIENTE_REVISION') {
    return 'badge-yellow';
  }
  if (estado === 'EN_ACOMPANAMIENTO') {
    return 'badge-mint';
  }
  return 'badge-lavender';
}

function formatAulaTag(item) {
  const cod = item.aula_nombre || item.nombre || '';
  if (!cod) {
    return 'Sin aula';
  }
  const curso = item.aula_curso || item.curso || '';
  const par = item.aula_paralelo || item.paralelo || '';
  return curso ? `Aula ${cod} · ${curso}${par ? ` "${par}"` : ''}` : `Aula ${cod}`;
}

function renderAulasFilter(aulas) {
  const currentAula = state.filterAulaId;
  const currentCurso = state.filterCurso;
  const currentParalelo = state.filterParalelo;

  clearElement(filterAulaSelect);
  const defaultOpt = document.createElement('option');
  defaultOpt.value = '';
  defaultOpt.textContent = 'Todas las aulas';
  filterAulaSelect.appendChild(defaultOpt);

  aulas.forEach((aula) => {
    const opt = document.createElement('option');
    opt.value = String(aula.id);
    opt.textContent = formatAulaTag(aula);
    if (currentAula && currentAula === String(aula.id)) {
      opt.selected = true;
    }
    filterAulaSelect.appendChild(opt);
  });

  btnPickDeceAula.classList.toggle('hidden', aulas.length <= 6);

  const cursos = Array.from(new Set(aulas.map((a) => a.curso).filter(Boolean))).sort();
  clearElement(filterCursoSelect);
  const cDef = document.createElement('option');
  cDef.value = '';
  cDef.textContent = 'Todos los cursos';
  filterCursoSelect.appendChild(cDef);
  cursos.forEach((c) => {
    const opt = document.createElement('option');
    opt.value = c;
    opt.textContent = c;
    if (currentCurso === c) {
      opt.selected = true;
    }
    filterCursoSelect.appendChild(opt);
  });

  const paralelos = Array.from(new Set(aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  clearElement(filterParaleloSelect);
  const pDef = document.createElement('option');
  pDef.value = '';
  pDef.textContent = 'Todos los paralelos';
  filterParaleloSelect.appendChild(pDef);
  paralelos.forEach((p) => {
    const opt = document.createElement('option');
    opt.value = p;
    opt.textContent = `Paralelo ${p}`;
    if (currentParalelo === p) {
      opt.selected = true;
    }
    filterParaleloSelect.appendChild(opt);
  });

  const periodos = Array.from(new Set(aulas.map((a) => a.periodo_lectivo).filter(Boolean))).sort().reverse();
  const prevPer = reportePeriodoSelect.value;
  clearElement(reportePeriodoSelect);
  const perDef = document.createElement('option');
  perDef.value = '';
  perDef.textContent = 'Todos los periodos';
  reportePeriodoSelect.appendChild(perDef);
  periodos.forEach((per) => {
    const opt = document.createElement('option');
    opt.value = per;
    opt.textContent = per;
    if (prevPer === per) {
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

function computePreviewKpis(casos) {
  const pendienteRevision = casos.filter((c) => c.estado === 'PENDIENTE_REVISION').length;
  const enAcompanamiento = casos.filter((c) => c.estado === 'EN_ACOMPANAMIENTO').length;
  return {
    casosActivos: pendienteRevision + enAcompanamiento,
    pendienteRevision,
    enAcompanamiento
  };
}

function renderPagination(pagination, count) {
  clearElement(decePaginationPages);
  if (!pagination || pagination.total === 0) {
    decePaginationBar.classList.add('hidden');
    return;
  }

  decePaginationBar.classList.remove('hidden');
  decePaginationInfo.textContent = `Mostrando ${count} de ${pagination.total} casos · Página ${pagination.page} de ${pagination.totalPages}`;

  if (pagination.totalPages <= 1) {
    return;
  }

  if (pagination.page > 1) {
    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'page-btn';
    prevBtn.textContent = '← Anterior';
    prevBtn.addEventListener('click', () => {
      state.page = pagination.page - 1;
      loadPanel();
    });
    decePaginationPages.appendChild(prevBtn);
  }

  const start = Math.max(1, pagination.page - 2);
  const end = Math.min(pagination.totalPages, start + 4);
  for (let p = start; p <= end; p += 1) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `page-btn${p === pagination.page ? ' active' : ''}`;
    btn.textContent = String(p);
    btn.addEventListener('click', () => {
      state.page = p;
      loadPanel();
    });
    decePaginationPages.appendChild(btn);
  }

  if (pagination.page < pagination.totalPages) {
    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'page-btn';
    nextBtn.textContent = 'Siguiente →';
    nextBtn.addEventListener('click', () => {
      state.page = pagination.page + 1;
      loadPanel();
    });
    decePaginationPages.appendChild(nextBtn);
  }
}

function renderCasosList(casos) {
  clearElement(casosListContainer);

  if (!casos || casos.length === 0) {
    decePaginationBar.classList.add('hidden');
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
    const cedTxt = caso.alumno_cedula ? `C.I. ${caso.alumno_cedula} · ` : '';
    aulaEl.textContent = `${cedTxt}${formatAulaTag(caso)} · ${caso.total_registros_marcados || 0} reg.`;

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
  renderPagination(state.pagination, casos.length);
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
  const cedLabel = caso.alumno_cedula ? `C.I. ${caso.alumno_cedula} · ` : '';
  const edadLabel = caso.alumno_edad !== undefined && caso.alumno_edad !== null ? `${caso.alumno_edad} años · ` : '';
  detalleMeta.textContent = `${cedLabel}${edadLabel}${formatAulaTag(caso)} · Docente: ${caso.docente_nombre || 'Por asignar'}`;
  detalleEstadoSelect.value = caso.estado;

  const puntajeLabel = caso.ultimo_puntaje ? `${caso.ultimo_puntaje} / 5` : '-';
  const catLabel = caso.ultima_categoria || 'Seguimiento';
  detalleUltimoMeta.textContent = `${catLabel} · Puntaje ${puntajeLabel}`;
  detalleUltimaObservacion.textContent =
    caso.ultima_observacion || 'Sin descripción registrada en el último reporte docente.';

  renderObservaciones(observaciones);
}

function renderReportes(reportes) {
  clearElement(deceReportesContainer);
  if (!reportes || reportes.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.style.marginBottom = '0';
    p.textContent = 'No hay registros consolidados para el periodo seleccionado.';
    deceReportesContainer.appendChild(p);
    return;
  }

  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';
  const thead = document.createElement('thead');
  const htr = document.createElement('tr');
  ['AULA', 'CURSO / PARALELO', 'TOTAL CASOS', 'PENDIENTES', 'EN ACOMPAÑAMIENTO', 'CERRADOS', 'PROMEDIO'].forEach((t) => {
    const th = document.createElement('th');
    th.textContent = t;
    htr.appendChild(th);
  });
  thead.appendChild(htr);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  reportes.forEach((r) => {
    const tr = document.createElement('tr');
    const tdAula = document.createElement('td');
    tdAula.style.fontWeight = '800';
    tdAula.textContent = `Aula ${r.aula_nombre}`;

    const tdCp = document.createElement('td');
    tdCp.textContent = `${r.aula_curso || r.aula_nivel}${r.aula_paralelo ? ` "${r.aula_paralelo}"` : ''}`;

    const tdTot = document.createElement('td');
    tdTot.textContent = String(r.total_casos || 0);

    const tdPen = document.createElement('td');
    tdPen.textContent = String(r.pendientes_revision || 0);

    const tdAcomp = document.createElement('td');
    tdAcomp.textContent = String(r.en_acompanamiento || 0);

    const tdCer = document.createElement('td');
    tdCer.textContent = String(r.cerrados || 0);

    const tdProm = document.createElement('td');
    tdProm.textContent = r.promedio_puntaje ? `${Number(r.promedio_puntaje).toFixed(1)} / 5` : '—';

    tr.appendChild(tdAula);
    tr.appendChild(tdCp);
    tr.appendChild(tdTot);
    tr.appendChild(tdPen);
    tr.appendChild(tdAcomp);
    tr.appendChild(tdCer);
    tr.appendChild(tdProm);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  wrap.appendChild(table);
  deceReportesContainer.appendChild(wrap);
}

async function loadReportes() {
  if (state.previewMode) {
    renderReportes([
      {
        aula_nombre: '303',
        aula_curso: 'Inicial 1',
        aula_paralelo: 'A',
        total_casos: 1,
        pendientes_revision: 1,
        en_acompanamiento: 0,
        cerrados: 0,
        promedio_puntaje: 2.0
      },
      {
        aula_nombre: '305',
        aula_curso: 'Inicial 2',
        aula_paralelo: 'A',
        total_casos: 1,
        pendientes_revision: 0,
        en_acompanamiento: 1,
        cerrados: 0,
        promedio_puntaje: 2.0
      }
    ]);
    return;
  }

  try {
    const q = state.reportePeriodo ? `?periodoLectivo=${encodeURIComponent(state.reportePeriodo)}` : '';
    const res = await apiRequest(`/api/dece/reportes${q}`);
    renderReportes(res.data.reportes || []);
  } catch (error) {
    showBanner(deceFeedbackAlert, 'error', error.message);
  }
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
  const q = state.search.trim().toLowerCase();
  const filtered = PREVIEW_CASOS.filter((item) => {
    const matchesAula = !state.filterAulaId || String(item.aula_id) === state.filterAulaId;
    const matchesEstado = !state.filterEstado || item.estado === state.filterEstado;
    const matchesCurso = !state.filterCurso || item.aula_curso === state.filterCurso;
    const matchesPar = !state.filterParalelo || item.aula_paralelo === state.filterParalelo;
    const hay = `${item.alumno_nombres} ${item.alumno_apellidos} ${item.alumno_cedula || ''} ${item.aula_nombre} ${item.aula_curso} ${item.aula_paralelo}`.toLowerCase();
    const matchesSearch = !q || hay.includes(q);
    return matchesAula && matchesEstado && matchesCurso && matchesPar && matchesSearch;
  });

  state.aulas = PREVIEW_AULAS;
  state.casos = filtered;
  state.pagination = { total: filtered.length, page: 1, pageSize: 10, totalPages: 1 };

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
  loadReportes();
}

const PREVIEW_FALLBACK_STATUSES = new Set([0, 401, 403, 404, 503]);

function buildPanelQuery() {
  const params = new URLSearchParams({ page: String(state.page), pageSize: '10' });
  if (state.filterAulaId) {
    params.set('aulaId', state.filterAulaId);
  }
  if (state.filterEstado) {
    params.set('estado', state.filterEstado);
  }
  if (state.filterCurso) {
    params.set('curso', state.filterCurso);
  }
  if (state.filterParalelo) {
    params.set('paralelo', state.filterParalelo);
  }
  if (state.search) {
    params.set('search', state.search);
  }
  return `?${params.toString()}`;
}

function enablePreviewMode() {
  state.previewMode = true;
  topbarUserLabel.textContent = 'Equipo DECE · Vista previa (Avance)';
  showBanner(
    deceModeBanner,
    'info',
    'Avance del Módulo DECE en modo vista previa: inicia sesión con una cuenta DECE para consultar y gestionar los casos reales de PostgreSQL.'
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
    state.pagination = data.pagination || {
      total: state.casos.length,
      page: 1,
      pageSize: 10,
      totalPages: 1
    };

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

let deceSearchTimer = null;
deceSearchInput.addEventListener('input', () => {
  clearTimeout(deceSearchTimer);
  deceSearchTimer = setTimeout(() => {
    state.search = deceSearchInput.value.trim();
    state.page = 1;
    loadPanel();
  }, 250);
});

filterCursoSelect.addEventListener('change', () => {
  state.filterCurso = filterCursoSelect.value;
  state.page = 1;
  loadPanel();
});

filterParaleloSelect.addEventListener('change', () => {
  state.filterParalelo = filterParaleloSelect.value;
  state.page = 1;
  loadPanel();
});

filterAulaSelect.addEventListener('change', () => {
  state.filterAulaId = filterAulaSelect.value;
  state.page = 1;
  loadPanel();
});

btnPickDeceAula.addEventListener('click', () => {
  const cursos = Array.from(new Set(state.aulas.map((a) => a.curso).filter(Boolean))).sort();
  const paralelos = Array.from(new Set(state.aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  openSelectorModal({
    title: 'Filtrar casos por aula',
    searchPlaceholder: 'Buscar por código numérico, curso o paralelo...',
    filters: [
      {
        key: 'curso',
        label: 'Curso',
        options: [{ value: '', label: 'Todos los cursos' }, ...cursos.map((c) => ({ value: c, label: c }))]
      },
      {
        key: 'paralelo',
        label: 'Paralelo',
        options: [{ value: '', label: 'Paralelo' }, ...paralelos.map((p) => ({ value: p, label: `Paralelo ${p}` }))]
      }
    ],
    items: state.aulas,
    filterPredicate: (item, f) => {
      if (f.curso && item.curso !== f.curso) {
        return false;
      }
      if (f.paralelo && item.paralelo !== f.paralelo) {
        return false;
      }
      return true;
    },
    renderItem: (aula) => ({
      id: aula.id,
      title: formatAulaTag(aula),
      subtitle: `${aula.nivel} · Periodo ${aula.periodo_lectivo}`,
      badge: `Aula ${aula.nombre}`,
      badgeClass: 'badge badge-lavender'
    }),
    selectedId: state.filterAulaId || null,
    allowEmpty: true,
    emptyLabel: 'Todas las aulas',
    onConfirm: (aula) => {
      state.filterAulaId = aula ? String(aula.id) : '';
      filterAulaSelect.value = state.filterAulaId;
      state.page = 1;
      loadPanel();
    }
  });
});

filterEstadoSelect.addEventListener('change', () => {
  state.filterEstado = filterEstadoSelect.value;
  state.page = 1;
  loadPanel();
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
    await Promise.all([loadPanel(), loadReportes()]);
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
    await Promise.all([selectCaso(state.selectedCasoId), loadReportes()]);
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
  if (!state.previewMode) {
    await loadReportes();
  }
})();
