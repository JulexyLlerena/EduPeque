import { apiRequest } from '../api.js';
import { requireDocenteSession } from '../auth-guard.js';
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
  DESTACADO: { text: 'Destacado', badgeClass: 'badge badge-mint' },
  ADECUADO: { text: 'Adecuado', badgeClass: 'badge badge-lavender' },
  EN_OBSERVACION: { text: 'En observación', badgeClass: 'badge badge-yellow' },
  REQUIERE_APOYO: { text: 'Requiere apoyo', badgeClass: 'badge badge-error' }
};

const REVISION_BADGES = {
  PENDIENTE: { text: 'Pendiente hoy', badgeClass: 'badge badge-yellow' },
  OBSERVADO: { text: 'Observado hoy', badgeClass: 'badge badge-mint' },
  MANTENIDO: { text: 'Estado mantenido', badgeClass: 'badge badge-lavender' },
  ACTUALIZADO: { text: 'Estado actualizado', badgeClass: 'badge badge-lavender' }
};

const state = {
  aulas: [],
  aulaId: null,
  alumnos: [],
  alumnosPagination: { total: 0, page: 1, pageSize: 12, totalPages: 1 },
  alumnoPage: 1,
  selectedAlumnoObj: null,
  alumnoId: null,
  search: '',
  stage: 1,
  categorias: [],
  selectedCategoriaId: null,
  selectedScore: null,
  modo: 'individual',
  integralDrafts: {},
  idempotencyKey: '',
  submitting: false,
  estadoHistorialVisible: false,
  acompanamientoVisible: false,
  estadoActualData: null,
  ultimaObservacion: null
};

const el = {
  alertWrap: document.getElementById('conductaAlertWrap'),
  alert: document.getElementById('conductaAlert'),
  btnReintentarCarga: document.getElementById('btnReintentarCarga'),
  topbarContext: document.getElementById('topbarContext'),
  btnToggleAcompanamiento: document.getElementById('btnToggleAcompanamiento'),
  btnCerrarAcompanamiento: document.getElementById('btnCerrarAcompanamiento'),
  accompanimentDrawer: document.getElementById('accompanimentDrawer'),
  accompanimentCountBadge: document.getElementById('accompanimentCountBadge'),
  accompanimentList: document.getElementById('accompanimentList'),
  stepPill1: document.getElementById('stepPill1'),
  stepPill2: document.getElementById('stepPill2'),
  stepPill3: document.getElementById('stepPill3'),
  stage1Section: document.getElementById('stage1Section'),
  stage2Section: document.getElementById('stage2Section'),
  stage3Section: document.getElementById('stage3Section'),
  kpiPendientesHoy: document.getElementById('kpiPendientesHoy'),
  kpiObservadosHoy: document.getElementById('kpiObservadosHoy'),
  kpiMantenidosHoy: document.getElementById('kpiMantenidosHoy'),
  kpiActualizadosHoy: document.getElementById('kpiActualizadosHoy'),
  aulaSelect: document.getElementById('aulaSelect'),
  btnPickAulaModal: document.getElementById('btnPickAulaModal'),
  alumnoSearchInput: document.getElementById('alumnoSearchInput'),
  btnPickAlumnoModal: document.getElementById('btnPickAlumnoModal'),
  studentCardsGrid: document.getElementById('studentCardsGrid'),
  studentPaginationBar: document.getElementById('studentPaginationBar'),
  studentPaginationInfo: document.getElementById('studentPaginationInfo'),
  studentPaginationPages: document.getElementById('studentPaginationPages'),
  btnBackToStage1: document.getElementById('btnBackToStage1'),
  btnVerHistorialDesdeFicha: document.getElementById('btnVerHistorialDesdeFicha'),
  studentAvatar: document.getElementById('studentAvatar'),
  fichaNombreAlumno: document.getElementById('fichaNombreAlumno'),
  studentAulaLabel: document.getElementById('studentAulaLabel'),
  studentMetaText: document.getElementById('studentMetaText'),
  studentEstadoBadge: document.getElementById('studentEstadoBadge'),
  studentBadge: document.getElementById('studentBadge'),
  fichaEstadoTexto: document.getElementById('fichaEstadoTexto'),
  studentStateMeta: document.getElementById('studentStateMeta'),
  fichaUltimaObsTitulo: document.getElementById('fichaUltimaObsTitulo'),
  fichaUltimaObsDetalle: document.getElementById('fichaUltimaObsDetalle'),
  btnMantenerEstado: document.getElementById('btnMantenerEstado'),
  btnOpenActualizarEstado: document.getElementById('btnOpenActualizarEstado'),
  btnIrRegistrar: document.getElementById('btnIrRegistrar'),
  btnToggleEstadoHistorial: document.getElementById('btnToggleEstadoHistorial'),
  estadoEditBox: document.getElementById('estadoEditBox'),
  estadoConductaSelect: document.getElementById('estadoConductaSelect'),
  estadoMotivoInput: document.getElementById('estadoMotivoInput'),
  btnActualizarEstado: document.getElementById('btnActualizarEstado'),
  btnCancelarEditEstado: document.getElementById('btnCancelarEditEstado'),
  estadoHistorialContainer: document.getElementById('estadoHistorialContainer'),
  btnBackToStage2: document.getElementById('btnBackToStage2'),
  stage3StudentSummary: document.getElementById('stage3StudentSummary'),
  currentTimestampLabel: document.getElementById('currentTimestampLabel'),
  tabModoIndividual: document.getElementById('tabModoIndividual'),
  tabModoIntegral: document.getElementById('tabModoIntegral'),
  panelModoIndividual: document.getElementById('panelModoIndividual'),
  panelModoIntegral: document.getElementById('panelModoIntegral'),
  categoriasGroup: document.getElementById('categoriasGroup'),
  categoriaError: document.getElementById('categoriaError'),
  puntajeButtons: document.querySelectorAll('#puntajeGroup .score-btn'),
  puntajeError: document.getElementById('puntajeError'),
  observacionInput: document.getElementById('observacionInput'),
  observacionError: document.getElementById('observacionError'),
  charCounter: document.getElementById('charCounter'),
  deceCheckbox: document.getElementById('deceCheckbox'),
  integralContainer: document.getElementById('integralCategoriesContainer'),
  integralError: document.getElementById('integralError'),
  conductaForm: document.getElementById('conductaForm'),
  btnLimpiarConducta: document.getElementById('btnLimpiarConducta'),
  btnGuardarConducta: document.getElementById('btnGuardarConducta'),
  postSaveActions: document.getElementById('postSaveActions'),
  btnPostSaveFicha: document.getElementById('btnPostSaveFicha'),
  btnPostSaveHistorial: document.getElementById('btnPostSaveHistorial'),
  btnContinuarSiguiente: document.getElementById('btnContinuarSiguiente')
};

function newRequestKey() {
  if (window.crypto && typeof window.crypto.randomUUID === 'function') {
    return window.crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function showPageAlert(type, message, allowRetry = false) {
  el.alertWrap.classList.remove('hidden');
  showBanner(el.alert, type, message);
  el.btnReintentarCarga.classList.toggle('hidden', !allowRetry);
}

function clearPageAlert() {
  hideBanner(el.alert);
  el.alertWrap.classList.add('hidden');
  el.btnReintentarCarga.classList.add('hidden');
}

function getActiveAula() {
  return state.aulas.find((a) => Number(a.id) === Number(state.aulaId)) || null;
}

function getSelectedAlumno() {
  return (
    state.alumnos.find((al) => Number(al.id) === Number(state.alumnoId)) ||
    (state.selectedAlumnoObj && Number(state.selectedAlumnoObj.id) === Number(state.alumnoId)
      ? state.selectedAlumnoObj
      : null)
  );
}

function formatAulaTag(aula) {
  if (!aula) {
    return '';
  }
  const cursoTxt = aula.curso || aula.nivel || '';
  const parTxt = aula.paralelo ? ` "${aula.paralelo}"` : '';
  return `Aula ${aula.nombre} · ${cursoTxt}${parTxt}`;
}

function formatEstadoInfo(codigo) {
  return ESTADO_LABELS[codigo] || {
    text: 'Sin estado asignado',
    badgeClass: 'badge badge-lavender'
  };
}

function updateHistorialLinks() {
  const url = state.alumnoId
    ? resolvePath(`/pages/docente/historial-alumnos.html?alumnoId=${encodeURIComponent(state.alumnoId)}`)
    : resolvePath('/pages/docente/historial-alumnos.html');
  el.btnVerHistorialDesdeFicha.href = url;
  el.btnPostSaveHistorial.href = url;
}

function setStage(stageNum) {
  state.stage = stageNum;
  el.stage1Section.classList.toggle('hidden', stageNum !== 1);
  el.stage2Section.classList.toggle('hidden', stageNum !== 2);
  el.stage3Section.classList.toggle('hidden', stageNum !== 3);

  const pills = [
    { node: el.stepPill1, num: 1 },
    { node: el.stepPill2, num: 2 },
    { node: el.stepPill3, num: 3 }
  ];
  pills.forEach(({ node, num }) => {
    node.classList.remove('active', 'completed');
    if (num === stageNum) {
      node.classList.add('active');
    } else if (num < stageNum) {
      node.classList.add('completed');
    }
  });
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function renderAulasSelect() {
  clearElement(el.aulaSelect);
  if (state.aulas.length === 0) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'Sin aulas asignadas';
    el.aulaSelect.appendChild(opt);
    el.btnPickAulaModal.classList.add('hidden');
    el.topbarContext.textContent = 'Docentes / Sin aulas asignadas';
    return;
  }

  state.aulas.forEach((aula) => {
    const opt = document.createElement('option');
    opt.value = String(aula.id);
    const total = Number(aula.total_alumnos ?? 0);
    opt.textContent = `${formatAulaTag(aula)} · ${total} est.`;
    if (Number(aula.id) === Number(state.aulaId)) {
      opt.selected = true;
    }
    el.aulaSelect.appendChild(opt);
  });

  el.btnPickAulaModal.classList.toggle('hidden', state.aulas.length <= 6);

  const active = getActiveAula();
  if (active) {
    el.topbarContext.textContent = `Docentes / ${formatAulaTag(active)}`;
  }
}

function createStudentCard(alumno) {
  const card = document.createElement('article');
  const isSelected = Number(alumno.id) === Number(state.alumnoId);
  card.className = `student-pick-card${isSelected ? ' is-selected' : ''}`;

  const header = document.createElement('div');
  header.className = 'student-card-header';

  const img = document.createElement('img');
  img.src = getAvatarPath(alumno.avatar_codigo);
  img.alt = `Avatar de ${alumno.nombres}`;
  img.className = 'avatar-circle';

  const info = document.createElement('div');
  info.className = 'student-card-info';
  const nameEl = document.createElement('div');
  nameEl.style.fontWeight = '800';
  nameEl.textContent = `${alumno.nombres} ${alumno.apellidos}`;
  const metaEl = document.createElement('div');
  metaEl.className = 'text-secondary';
  metaEl.style.fontSize = '0.82rem';
  const cedTxt = alumno.cedula ? `C.I. ${alumno.cedula} · ` : '';
  metaEl.textContent = `${cedTxt}${alumno.edad} años · ${alumno.total_registros} obs. en aula`;
  info.appendChild(nameEl);
  info.appendChild(metaEl);

  header.appendChild(img);
  header.appendChild(info);

  const badges = document.createElement('div');
  badges.style.display = 'flex';
  badges.style.gap = '6px';
  badges.style.flexWrap = 'wrap';

  const revInfo = REVISION_BADGES[alumno.revision_hoy_estado] || REVISION_BADGES.PENDIENTE;
  const revBadge = document.createElement('span');
  revBadge.className = revInfo.badgeClass;
  revBadge.textContent = revInfo.text;
  badges.appendChild(revBadge);

  if (alumno.requiere_seguimiento) {
    const deceBadge = document.createElement('span');
    deceBadge.className = 'badge badge-yellow';
    deceBadge.textContent = 'Seguimiento DECE';
    badges.appendChild(deceBadge);
  }

  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'btn btn-lavender btn-sm btn-block';
  btn.textContent = 'Seleccionar estudiante →';
  btn.addEventListener('click', () => openAlumnoFicha(alumno.id, alumno));

  card.appendChild(header);
  card.appendChild(badges);
  card.appendChild(btn);
  return card;
}

function renderStudentPagination() {
  const pag = state.alumnosPagination;
  clearElement(el.studentPaginationPages);

  if (!pag || pag.total === 0) {
    el.studentPaginationBar.classList.add('hidden');
    return;
  }

  el.studentPaginationBar.classList.remove('hidden');
  el.studentPaginationInfo.textContent = `Mostrando ${state.alumnos.length} de ${pag.total} estudiantes · Página ${pag.page} de ${pag.totalPages}`;

  if (pag.totalPages <= 1) {
    return;
  }

  if (pag.page > 1) {
    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'page-btn';
    prevBtn.textContent = '← Anterior';
    prevBtn.addEventListener('click', () => {
      state.alumnoPage = pag.page - 1;
      loadAulaStudents();
    });
    el.studentPaginationPages.appendChild(prevBtn);
  }

  const start = Math.max(1, pag.page - 2);
  const end = Math.min(pag.totalPages, start + 4);
  for (let p = start; p <= end; p += 1) {
    const pBtn = document.createElement('button');
    pBtn.type = 'button';
    pBtn.className = `page-btn${p === pag.page ? ' active' : ''}`;
    pBtn.textContent = String(p);
    pBtn.addEventListener('click', () => {
      state.alumnoPage = p;
      loadAulaStudents();
    });
    el.studentPaginationPages.appendChild(pBtn);
  }

  if (pag.page < pag.totalPages) {
    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'page-btn';
    nextBtn.textContent = 'Siguiente →';
    nextBtn.addEventListener('click', () => {
      state.alumnoPage = pag.page + 1;
      loadAulaStudents();
    });
    el.studentPaginationPages.appendChild(nextBtn);
  }
}

function renderStage1Students() {
  clearElement(el.studentCardsGrid);

  if (state.alumnos.length === 0) {
    el.studentPaginationBar.classList.add('hidden');
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    empty.style.gridColumn = '1 / -1';
    const h3 = document.createElement('h3');
    h3.textContent = state.search
      ? 'Sin coincidencias'
      : 'Esta aula aún no tiene estudiantes matriculados';
    const p = document.createElement('p');
    p.textContent = state.search
      ? 'No se encontraron estudiantes con ese nombre, cédula, curso o paralelo en el aula seleccionada.'
      : 'Selecciona otra aula o solicita al docente administrador realizar la matrícula.';
    empty.appendChild(h3);
    empty.appendChild(p);
    el.studentCardsGrid.appendChild(empty);
    return;
  }

  state.alumnos.forEach((al) => {
    el.studentCardsGrid.appendChild(createStudentCard(al));
  });
  renderStudentPagination();
}

function renderEstadoHistorialList(hist) {
  clearElement(el.estadoHistorialContainer);
  if (hist.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.style.fontSize = '0.82rem';
    p.style.marginBottom = '0';
    p.textContent = 'Aún no existen cambios explícitos registrados para este estudiante en esta aula.';
    el.estadoHistorialContainer.appendChild(p);
    return;
  }

  const list = document.createElement('div');
  list.className = 'recent-timeline-list';
  hist.slice(0, 6).forEach((row) => {
    const item = document.createElement('div');
    item.className = 'recent-timeline-item';
    const nuevoTxt = formatEstadoInfo(row.estado_nuevo).text;
    const prevTxt = row.estado_anterior
      ? formatEstadoInfo(row.estado_anterior).text
      : 'Sin estado previo';
    const head = document.createElement('div');
    head.style.fontSize = '0.84rem';
    head.style.fontWeight = '700';
    head.textContent = row.tipo_accion === 'MANTENIDO'
      ? `Mantuvo estado: ${nuevoTxt}`
      : `Actualizó de ${prevTxt} a ${nuevoTxt}`;
    const sub = document.createElement('div');
    sub.className = 'text-secondary';
    sub.style.fontSize = '0.78rem';
    const motivoTxt = row.motivo ? ` · ${row.motivo}` : '';
    sub.textContent = `${formatDateTimeEs(row.fecha_cambio)} · ${row.docente_nombre}${motivoTxt}`;
    item.appendChild(head);
    item.appendChild(sub);
    list.appendChild(item);
  });
  el.estadoHistorialContainer.appendChild(list);
}

function renderEstadoFicha(estadoData) {
  const actual = estadoData?.estadoActual || null;
  const hist = estadoData?.historialEstados || [];
  el.btnToggleEstadoHistorial.textContent = `Historial de cambios (${hist.length})`;

  if (actual) {
    const info = formatEstadoInfo(actual.estado_actual);
    el.studentEstadoBadge.className = info.badgeClass;
    el.studentEstadoBadge.textContent = `Estado: ${info.text}`;
    el.fichaEstadoTexto.textContent = info.text;
    el.estadoConductaSelect.value = actual.estado_actual;
    const fechaTxt = formatDateTimeEs(actual.updated_at);
    const accionTxt = actual.ultimo_tipo_revision === 'MANTENIDO'
      ? `Confirmado sin cambios por ${actual.mantenido_por_nombre || 'docente'}`
      : `Actualizado por ${actual.actualizado_por_nombre || 'docente'}`;
    const obsTxt = actual.observacion_estado ? ` · "${actual.observacion_estado}"` : '';
    el.studentStateMeta.textContent = `${accionTxt} · ${fechaTxt}${obsTxt}`;
  } else {
    const pend = Boolean(estadoData?.migracionPendiente);
    el.studentEstadoBadge.className = 'badge badge-lavender';
    el.studentEstadoBadge.textContent = pend ? 'Estado: Requiere migración 003' : 'Estado: Sin asignar';
    el.fichaEstadoTexto.textContent = pend ? 'Requiere aplicar migración 003 en PostgreSQL' : 'Sin estado asignado';
    el.estadoConductaSelect.value = 'ADECUADO';
    el.studentStateMeta.textContent = pend
      ? 'Puedes registrar conductas normalmente. Para guardar o mantener el estado por aula aplica database/migrations/003_conducta_estado_e_idempotencia.sql.'
      : 'Permanece guardado entre días y sesiones hasta que decidas modificarlo.';
  }

  renderEstadoHistorialList(hist);
}

function renderFichaHeaderAndUltimaObs(alumno, ultima) {
  const aula = getActiveAula();
  updateHistorialLinks();

  el.studentAvatar.src = getAvatarPath(alumno.avatar_codigo);
  el.fichaNombreAlumno.textContent = `${alumno.nombres} ${alumno.apellidos}`;
  el.studentAulaLabel.textContent = aula ? formatAulaTag(aula) : '';
  const cedTxt = alumno.cedula ? `C.I. ${alumno.cedula} · ` : '';
  el.studentMetaText.textContent = `${cedTxt}${alumno.edad} años · ${alumno.total_registros} observaciones en esta aula`;
  el.stage3StudentSummary.textContent = `${alumno.nombres} ${alumno.apellidos} · ${aula ? `Aula ${aula.nombre}` : ''}`;

  el.studentBadge.classList.remove('hidden');
  el.studentBadge.className = alumno.requiere_seguimiento ? 'badge badge-yellow' : 'badge badge-mint';
  el.studentBadge.textContent = alumno.requiere_seguimiento ? 'En seguimiento DECE' : 'Sin novedades';

  if (ultima) {
    el.fichaUltimaObsTitulo.textContent = `${ultima.categoria_nombre} (${ultima.puntaje}/5) — ${ultima.observacion}`;
    el.fichaUltimaObsDetalle.textContent = `${formatDateTimeEs(ultima.fecha_registro)} · ${ultima.docente_nombre}`;
  } else {
    el.fichaUltimaObsTitulo.textContent = 'Sin observaciones previas en esta aula';
    el.fichaUltimaObsDetalle.textContent = 'Puedes registrar la primera observación cuando corresponda.';
  }
}

async function refreshAlumnoFichaData() {
  const alumno = getSelectedAlumno();
  if (!alumno || !state.aulaId) {
    return;
  }

  const [recRes, estRes] = await Promise.all([
    apiRequest(
      `/api/docente/alumnos/${encodeURIComponent(alumno.id)}/conducta-reciente` +
      `?aulaId=${encodeURIComponent(state.aulaId)}&limit=1`
    ),
    apiRequest(
      `/api/docente/alumnos/${encodeURIComponent(alumno.id)}/estado-conducta` +
      `?aulaId=${encodeURIComponent(state.aulaId)}`
    )
  ]);

  state.ultimaObservacion = (recRes.data.registros || [])[0] || null;
  state.estadoActualData = estRes.data;
  renderFichaHeaderAndUltimaObs(alumno, state.ultimaObservacion);
  renderEstadoFicha(state.estadoActualData);
}

async function openAlumnoFicha(alumnoId, alumnoObj = null) {
  clearPageAlert();
  state.alumnoId = Number(alumnoId);
  if (alumnoObj) {
    state.selectedAlumnoObj = alumnoObj;
    if (alumnoObj.aula_id && Number(alumnoObj.aula_id) !== Number(state.aulaId)) {
      state.aulaId = Number(alumnoObj.aula_id);
      renderAulasSelect();
      await refreshAulaData();
    }
  }
  state.idempotencyKey = newRequestKey();
  el.estadoEditBox.classList.add('hidden');
  el.postSaveActions.classList.add('hidden');

  try {
    await refreshAlumnoFichaData();
    renderStage1Students();
    setStage(2);
  } catch (error) {
    showPageAlert('error', error.message, false);
  }
}

function getAccompanimentLabel(item) {
  if (item.seguimiento_dece_estado === 'PENDIENTE_REVISION') {
    return { text: 'Pendiente revisión DECE', cls: 'badge badge-yellow' };
  }
  if (item.seguimiento_dece_estado === 'EN_ACOMPANAMIENTO') {
    return { text: 'En seguimiento DECE', cls: 'badge badge-yellow' };
  }
  if (item.estado_conducta_actual === 'REQUIERE_APOYO') {
    return { text: 'Requiere apoyo', cls: 'badge badge-error' };
  }
  return { text: 'Requiere acompañamiento', cls: 'badge badge-lavender' };
}

function renderAcompanamientoPanel(data) {
  const diario = data.seguimientoDiario || {};
  el.kpiPendientesHoy.textContent = String(diario.pendientesRevisionHoy ?? 0);
  el.kpiObservadosHoy.textContent = String(diario.conNuevasObservacionesHoy ?? 0);
  el.kpiMantenidosHoy.textContent = String(diario.estadoMantenidoHoy ?? 0);
  el.kpiActualizadosHoy.textContent = String(diario.estadoActualizadoHoy ?? 0);

  const items = data.acompanamiento || [];
  el.accompanimentCountBadge.textContent = String(items.length);
  clearElement(el.accompanimentList);

  if (items.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'text-secondary';
    empty.style.fontSize = '0.86rem';
    empty.style.marginBottom = '0';
    empty.textContent = 'Todos los estudiantes de esta aula se encuentran sin alertas activas.';
    el.accompanimentList.appendChild(empty);
    return;
  }

  items.forEach((item) => {
    const box = document.createElement('div');
    box.className = 'accompaniment-item';

    const head = document.createElement('div');
    head.className = 'accompaniment-item-head';
    const name = document.createElement('strong');
    name.textContent = `${item.nombres} ${item.apellidos}`;
    const tagInfo = getAccompanimentLabel(item);
    const badge = document.createElement('span');
    badge.className = tagInfo.cls;
    badge.textContent = tagInfo.text;
    head.appendChild(name);
    head.appendChild(badge);

    const detail = document.createElement('div');
    detail.className = 'text-secondary';
    detail.style.fontSize = '0.8rem';
    detail.textContent = item.ultima_fecha_registro
      ? `Última observación: ${item.ultima_categoria_nombre} (${item.ultimo_puntaje}/5) · ${formatDateTimeEs(item.ultima_fecha_registro)}`
      : 'Seguimiento activo en esta aula.';

    const actions = document.createElement('div');
    actions.className = 'accompaniment-item-actions';
    const btnFicha = document.createElement('button');
    btnFicha.type = 'button';
    btnFicha.className = 'btn btn-lavender btn-sm';
    btnFicha.textContent = 'Abrir ficha';
    btnFicha.addEventListener('click', () => {
      state.acompanamientoVisible = false;
      el.accompanimentDrawer.classList.add('hidden');
      openAlumnoFicha(item.alumno_id);
    });
    const histLink = document.createElement('a');
    histLink.className = 'btn btn-secondary btn-sm';
    histLink.href = resolvePath(`/pages/docente/historial-alumnos.html?alumnoId=${encodeURIComponent(item.alumno_id)}`);
    histLink.textContent = 'Historial →';
    actions.appendChild(btnFicha);
    actions.appendChild(histLink);

    box.appendChild(head);
    box.appendChild(detail);
    box.appendChild(actions);
    el.accompanimentList.appendChild(box);
  });
}

function renderCategoriasIndividual() {
  clearElement(el.categoriasGroup);
  state.categorias.forEach((cat, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    const isActive = state.selectedCategoriaId ? state.selectedCategoriaId === cat.id : idx === 0;
    btn.className = `pill-option${isActive ? ' active' : ''}`;
    btn.textContent = cat.nombre;
    if (isActive) {
      state.selectedCategoriaId = cat.id;
    }
    btn.addEventListener('click', () => {
      el.categoriasGroup.querySelectorAll('.pill-option').forEach((n) => n.classList.remove('active'));
      btn.classList.add('active');
      state.selectedCategoriaId = cat.id;
      el.categoriaError.classList.add('hidden');
      state.idempotencyKey = newRequestKey();
    });
    el.categoriasGroup.appendChild(btn);
  });
}

function initIntegralDrafts() {
  const next = {};
  state.categorias.forEach((cat, idx) => {
    next[cat.id] = {
      enabled: idx === 0,
      puntaje: null,
      observacion: '',
      requiereSeguimientoDece: false
    };
  });
  state.integralDrafts = next;
}

function createIntegralCategoryCard(cat) {
  const draft = state.integralDrafts[cat.id];
  const card = document.createElement('div');
  card.className = `integral-category-card${draft.enabled ? ' is-selected' : ' is-skipped'}`;

  const head = document.createElement('div');
  head.className = 'integral-card-head';
  const toggleLabel = document.createElement('label');
  toggleLabel.className = 'integral-toggle-label';
  const toggleCb = document.createElement('input');
  toggleCb.type = 'checkbox';
  toggleCb.checked = Boolean(draft.enabled);
  const titleSpan = document.createElement('span');
  titleSpan.textContent = cat.nombre;
  toggleLabel.appendChild(toggleCb);
  toggleLabel.appendChild(titleSpan);
  const hint = document.createElement('span');
  hint.className = 'text-secondary';
  hint.style.fontSize = '0.78rem';
  hint.textContent = draft.enabled ? 'Incluida' : 'Omitida';
  head.appendChild(toggleLabel);
  head.appendChild(hint);

  const body = document.createElement('div');
  body.className = `integral-card-body${draft.enabled ? '' : ' hidden'}`;

  const scoreWrap = document.createElement('div');
  scoreWrap.className = 'score-scale score-scale-sm';
  [1, 2, 3, 4, 5].forEach((val) => {
    const sBtn = document.createElement('button');
    sBtn.type = 'button';
    sBtn.className = `score-btn${draft.puntaje === val ? ' active' : ''}`;
    sBtn.textContent = String(val);
    sBtn.addEventListener('click', () => {
      draft.puntaje = val;
      scoreWrap.querySelectorAll('.score-btn').forEach((n) => n.classList.remove('active'));
      sBtn.classList.add('active');
      el.integralError.classList.add('hidden');
      state.idempotencyKey = newRequestKey();
    });
    scoreWrap.appendChild(sBtn);
  });

  const textarea = document.createElement('textarea');
  textarea.className = 'form-control';
  textarea.rows = 2;
  textarea.maxLength = 500;
  textarea.value = draft.observacion;
  textarea.placeholder = `Describe lo observado en ${cat.nombre} (5 a 500 caracteres)...`;

  const footerRow = document.createElement('div');
  footerRow.style.display = 'flex';
  footerRow.style.justifyContent = 'space-between';
  footerRow.style.alignItems = 'center';
  footerRow.style.gap = '10px';
  footerRow.style.flexWrap = 'wrap';

  const deceLbl = document.createElement('label');
  deceLbl.style.display = 'inline-flex';
  deceLbl.style.alignItems = 'center';
  deceLbl.style.gap = '6px';
  deceLbl.style.fontSize = '0.84rem';
  deceLbl.style.fontWeight = '700';
  deceLbl.style.cursor = 'pointer';
  const deceCb = document.createElement('input');
  deceCb.type = 'checkbox';
  deceCb.checked = Boolean(draft.requiereSeguimientoDece);
  deceCb.addEventListener('change', () => {
    draft.requiereSeguimientoDece = deceCb.checked;
    state.idempotencyKey = newRequestKey();
  });
  const deceText = document.createElement('span');
  deceText.textContent = 'Seguimiento DECE';
  deceLbl.appendChild(deceCb);
  deceLbl.appendChild(deceText);

  const counter = document.createElement('span');
  counter.className = 'text-secondary';
  counter.style.fontSize = '0.78rem';
  counter.textContent = `${draft.observacion.length} / 500`;

  textarea.addEventListener('input', () => {
    draft.observacion = textarea.value;
    counter.textContent = `${textarea.value.length} / 500`;
    el.integralError.classList.add('hidden');
    state.idempotencyKey = newRequestKey();
  });

  footerRow.appendChild(deceLbl);
  footerRow.appendChild(counter);
  body.appendChild(scoreWrap);
  body.appendChild(textarea);
  body.appendChild(footerRow);

  toggleCb.addEventListener('change', () => {
    draft.enabled = toggleCb.checked;
    card.className = `integral-category-card${draft.enabled ? ' is-selected' : ' is-skipped'}`;
    hint.textContent = draft.enabled ? 'Incluida' : 'Omitida';
    body.classList.toggle('hidden', !draft.enabled);
    el.integralError.classList.add('hidden');
    state.idempotencyKey = newRequestKey();
  });

  card.appendChild(head);
  card.appendChild(body);
  return card;
}

function renderIntegralCategories() {
  clearElement(el.integralContainer);
  state.categorias.forEach((cat) => {
    el.integralContainer.appendChild(createIntegralCategoryCard(cat));
  });
}

function switchModo(nextModo) {
  state.modo = nextModo;
  const isIntegral = nextModo === 'integral';
  el.tabModoIndividual.classList.toggle('active', !isIntegral);
  el.tabModoIndividual.setAttribute('aria-selected', String(!isIntegral));
  el.tabModoIntegral.classList.toggle('active', isIntegral);
  el.tabModoIntegral.setAttribute('aria-selected', String(isIntegral));
  el.panelModoIndividual.classList.toggle('hidden', isIntegral);
  el.panelModoIntegral.classList.toggle('hidden', !isIntegral);
  el.btnGuardarConducta.textContent = isIntegral
    ? 'Guardar evaluación integral'
    : 'Guardar observación';
  el.integralError.classList.add('hidden');
  state.idempotencyKey = newRequestKey();
}

function clearFormFields() {
  state.selectedScore = null;
  el.puntajeButtons.forEach((b) => b.classList.remove('active'));
  el.observacionInput.value = '';
  el.observacionInput.classList.remove('is-invalid');
  el.charCounter.textContent = '0 / 500 caracteres';
  el.deceCheckbox.checked = false;
  el.categoriaError.classList.add('hidden');
  el.puntajeError.classList.add('hidden');
  el.observacionError.classList.add('hidden');
  el.integralError.classList.add('hidden');
  initIntegralDrafts();
  renderIntegralCategories();
  state.idempotencyKey = newRequestKey();
}

function validateIndividualForm() {
  let valid = true;
  if (!state.selectedCategoriaId) {
    el.categoriaError.classList.remove('hidden');
    valid = false;
  }
  if (!state.selectedScore) {
    el.puntajeError.classList.remove('hidden');
    valid = false;
  }
  const obs = el.observacionInput.value.trim();
  if (obs.length < 5 || obs.length > 500) {
    el.observacionInput.classList.add('is-invalid');
    el.observacionError.classList.remove('hidden');
    valid = false;
  } else {
    el.observacionInput.classList.remove('is-invalid');
    el.observacionError.classList.add('hidden');
  }
  return valid ? obs : null;
}

function collectIntegralEvaluations() {
  const active = state.categorias
    .map((cat) => ({ cat, draft: state.integralDrafts[cat.id] }))
    .filter(({ draft }) => draft && draft.enabled);

  if (active.length === 0) {
    el.integralError.textContent = 'Activa al menos una categoría para guardar la evaluación integral.';
    el.integralError.classList.remove('hidden');
    return null;
  }

  const evaluaciones = [];
  for (const { cat, draft } of active) {
    const obs = (draft.observacion || '').trim();
    if (!draft.puntaje) {
      el.integralError.textContent = `Selecciona un puntaje (1 a 5) para ${cat.nombre}.`;
      el.integralError.classList.remove('hidden');
      return null;
    }
    if (obs.length < 5 || obs.length > 500) {
      el.integralError.textContent = `La descripción de ${cat.nombre} debe tener entre 5 y 500 caracteres.`;
      el.integralError.classList.remove('hidden');
      return null;
    }
    evaluaciones.push({
      categoriaId: cat.id,
      puntaje: draft.puntaje,
      observacion: obs,
      requiereSeguimientoDece: Boolean(draft.requiereSeguimientoDece)
    });
  }
  return evaluaciones;
}

async function loadAulaStudents() {
  if (!state.aulaId) {
    return;
  }
  const p = new URLSearchParams({
    aulaId: String(state.aulaId),
    page: String(state.alumnoPage),
    pageSize: '12'
  });
  if (state.search.trim()) {
    p.set('search', state.search.trim());
  }
  const alumRes = await apiRequest(`/api/docente/alumnos?${p.toString()}`);
  state.alumnos = alumRes.data.alumnos || [];
  state.alumnosPagination = alumRes.data.pagination || {
    total: state.alumnos.length,
    page: 1,
    pageSize: 12,
    totalPages: 1
  };
  renderStage1Students();
}

async function refreshAulaData() {
  if (!state.aulaId) {
    return;
  }
  const [, acompRes] = await Promise.all([
    loadAulaStudents(),
    apiRequest(`/api/docente/seguimiento-acompanamiento?aulaId=${encodeURIComponent(state.aulaId)}`)
  ]);
  renderAcompanamientoPanel(acompRes.data);
}

async function openInitialAlumnoIfRequested(alumnoIdParam) {
  if (!alumnoIdParam) {
    setStage(1);
    return;
  }
  const localMatch = state.alumnos.find((a) => String(a.id) === String(alumnoIdParam));
  if (localMatch) {
    await openAlumnoFicha(alumnoIdParam, localMatch);
    return;
  }
  const histRes = await apiRequest(`/api/docente/alumnos/${encodeURIComponent(alumnoIdParam)}/historial?page=1`);
  const alData = histRes.data?.alumno;
  if (alData) {
    await openAlumnoFicha(alData.id, { ...alData, total_registros: histRes.data.kpis?.registrosTotales || 0 });
  } else {
    setStage(1);
  }
}

async function loadInitialModule(aulaIdParam, alumnoIdParam) {
  clearPageAlert();
  try {
    const initParams = new URLSearchParams({ page: '1', pageSize: '12' });
    if (aulaIdParam) {
      initParams.set('aulaId', aulaIdParam);
    }
    const [catRes, alumRes] = await Promise.all([
      apiRequest('/api/docente/categorias'),
      apiRequest(`/api/docente/alumnos?${initParams.toString()}`)
    ]);

    state.categorias = catRes.data.categorias || [];
    state.aulas = alumRes.data.aulas || [];
    state.aulaId = alumRes.data.aulaId || (state.aulas[0] ? state.aulas[0].id : null);
    state.alumnos = alumRes.data.alumnos || [];
    state.alumnosPagination = alumRes.data.pagination || {
      total: state.alumnos.length,
      page: 1,
      pageSize: 12,
      totalPages: 1
    };

    renderAulasSelect();
    renderCategoriasIndividual();
    initIntegralDrafts();
    renderIntegralCategories();
    renderStage1Students();

    if (!state.aulaId) {
      showPageAlert('warning', 'Todavía no tienes aulas activas asignadas para registrar conductas.', false);
      return;
    }

    const acompRes = await apiRequest(
      `/api/docente/seguimiento-acompanamiento?aulaId=${encodeURIComponent(state.aulaId)}`
    );
    renderAcompanamientoPanel(acompRes.data);
    await openInitialAlumnoIfRequested(alumnoIdParam);
  } catch (error) {
    const extraHint = error.status === 404
      ? ' Posible conflicto en http://localhost:3000 (verifica que no siga activo Node.js en lugar de FastAPI).'
      : ' Verifica que el servidor Python (FastAPI) y PostgreSQL 17 estén ejecutándose en http://localhost:3000.';
    showPageAlert('error', `${error.message}${extraHint}`, true);
  }
}

async function handleConductaSubmit(event) {
  event.preventDefault();
  if (state.submitting) {
    return;
  }
  clearPageAlert();

  if (!state.alumnoId || !state.aulaId) {
    showPageAlert('warning', 'Selecciona primero un aula y un estudiante en la Etapa 1.');
    return;
  }

  let endpoint = '/api/docente/conducta';
  let payload = null;
  const reqKey = state.idempotencyKey || newRequestKey();
  state.idempotencyKey = reqKey;

  if (state.modo === 'integral') {
    const evaluaciones = collectIntegralEvaluations();
    if (!evaluaciones) {
      return;
    }
    endpoint = '/api/docente/conducta/integral';
    payload = {
      alumnoId: state.alumnoId,
      aulaId: state.aulaId,
      evaluaciones,
      idempotencyKey: reqKey
    };
  } else {
    const obs = validateIndividualForm();
    if (!obs) {
      return;
    }
    payload = {
      alumnoId: state.alumnoId,
      aulaId: state.aulaId,
      categoriaId: state.selectedCategoriaId,
      puntaje: state.selectedScore,
      observacion: obs,
      requiereSeguimientoDece: el.deceCheckbox.checked,
      idempotencyKey: reqKey
    };
  }

  state.submitting = true;
  el.btnGuardarConducta.disabled = true;

  try {
    const res = await apiRequest(endpoint, {
      method: 'POST',
      body: JSON.stringify(payload)
    });
    const fechaTxt = res.data?.fechaRegistro ? formatDateTimeEs(res.data.fechaRegistro) : 'fecha del servidor';
    const extraCount = Array.isArray(res.data?.registros)
      ? ` (${res.data.registros.length} categorías en la misma sesión)`
      : '';
    showPageAlert('success', `${res.message}${extraCount} · Guardado el ${fechaTxt}.`);
    el.currentTimestampLabel.textContent = `Último guardado: ${fechaTxt}`;
    clearFormFields();
    el.postSaveActions.classList.remove('hidden');
    await Promise.all([refreshAulaData(), refreshAlumnoFichaData()]);
  } catch (error) {
    showPageAlert('error', error.message, false);
  } finally {
    state.submitting = false;
    el.btnGuardarConducta.disabled = false;
  }
}

async function handleEstadoUpdate(tipoAccion) {
  if (!state.alumnoId || !state.aulaId || state.submitting) {
    return;
  }
  clearPageAlert();
  el.btnMantenerEstado.disabled = true;
  el.btnActualizarEstado.disabled = true;

  try {
    const res = await apiRequest(
      `/api/docente/alumnos/${encodeURIComponent(state.alumnoId)}/estado-conducta`,
      {
        method: 'PUT',
        body: JSON.stringify({
          aulaId: state.aulaId,
          estadoConducta: el.estadoConductaSelect.value,
          tipoAccion,
          motivo: el.estadoMotivoInput.value.trim() || null
        })
      }
    );
    el.estadoMotivoInput.value = '';
    el.estadoEditBox.classList.add('hidden');
    showPageAlert('success', res.message);
    await Promise.all([refreshAulaData(), refreshAlumnoFichaData()]);
  } catch (error) {
    showPageAlert('error', error.message, false);
  } finally {
    el.btnMantenerEstado.disabled = false;
    el.btnActualizarEstado.disabled = false;
  }
}

el.puntajeButtons.forEach((btn) => {
  btn.addEventListener('click', () => {
    el.puntajeButtons.forEach((item) => item.classList.remove('active'));
    btn.classList.add('active');
    state.selectedScore = Number(btn.dataset.score);
    el.puntajeError.classList.add('hidden');
    state.idempotencyKey = newRequestKey();
  });
});

el.observacionInput.addEventListener('input', () => {
  const len = el.observacionInput.value.length;
  const trimmedLen = el.observacionInput.value.trim().length;
  el.charCounter.textContent = `${len} / 500 caracteres`;
  state.idempotencyKey = newRequestKey();
  if (trimmedLen >= 5 && trimmedLen <= 500) {
    el.observacionInput.classList.remove('is-invalid');
    el.observacionError.classList.add('hidden');
  }
});

el.deceCheckbox.addEventListener('change', () => {
  state.idempotencyKey = newRequestKey();
});

el.btnToggleAcompanamiento.addEventListener('click', () => {
  state.acompanamientoVisible = !state.acompanamientoVisible;
  el.accompanimentDrawer.classList.toggle('hidden', !state.acompanamientoVisible);
});

el.btnCerrarAcompanamiento.addEventListener('click', () => {
  state.acompanamientoVisible = false;
  el.accompanimentDrawer.classList.add('hidden');
});

el.btnBackToStage1.addEventListener('click', () => {
  clearPageAlert();
  setStage(1);
});

el.btnBackToStage2.addEventListener('click', () => {
  clearPageAlert();
  setStage(2);
});

el.btnIrRegistrar.addEventListener('click', () => {
  clearPageAlert();
  el.postSaveActions.classList.add('hidden');
  setStage(3);
});

el.btnPostSaveFicha.addEventListener('click', () => {
  setStage(2);
});

el.btnContinuarSiguiente.addEventListener('click', () => {
  clearPageAlert();
  el.postSaveActions.classList.add('hidden');
  setStage(1);
});

el.btnOpenActualizarEstado.addEventListener('click', () => {
  el.estadoEditBox.classList.toggle('hidden');
});

el.btnCancelarEditEstado.addEventListener('click', () => {
  el.estadoEditBox.classList.add('hidden');
});

el.btnToggleEstadoHistorial.addEventListener('click', () => {
  state.estadoHistorialVisible = !state.estadoHistorialVisible;
  el.estadoHistorialContainer.classList.toggle('hidden', !state.estadoHistorialVisible);
});

el.btnMantenerEstado.addEventListener('click', () => handleEstadoUpdate('MANTENIDO'));
el.btnActualizarEstado.addEventListener('click', () => handleEstadoUpdate('ACTUALIZADO'));
el.tabModoIndividual.addEventListener('click', () => switchModo('individual'));
el.tabModoIntegral.addEventListener('click', () => switchModo('integral'));
el.btnLimpiarConducta.addEventListener('click', () => {
  clearPageAlert();
  clearFormFields();
});
el.conductaForm.addEventListener('submit', handleConductaSubmit);

el.aulaSelect.addEventListener('change', async () => {
  clearPageAlert();
  state.aulaId = Number(el.aulaSelect.value) || null;
  state.alumnoId = null;
  state.selectedAlumnoObj = null;
  state.search = '';
  state.alumnoPage = 1;
  el.alumnoSearchInput.value = '';
  renderAulasSelect();
  setStage(1);
  try {
    await refreshAulaData();
  } catch (error) {
    showPageAlert('error', error.message, true);
  }
});

let searchStudentTimer = null;
el.alumnoSearchInput.addEventListener('input', () => {
  clearTimeout(searchStudentTimer);
  searchStudentTimer = setTimeout(() => {
    state.search = el.alumnoSearchInput.value;
    state.alumnoPage = 1;
    loadAulaStudents();
  }, 250);
});

el.btnPickAulaModal.addEventListener('click', () => {
  const cursos = Array.from(new Set(state.aulas.map((a) => a.curso).filter(Boolean))).sort();
  const paralelos = Array.from(new Set(state.aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  openSelectorModal({
    title: 'Seleccionar aula de trabajo',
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
      badge: `${aula.total_alumnos || 0} est.`,
      badgeClass: 'badge badge-mint'
    }),
    selectedId: state.aulaId,
    onConfirm: async (aula) => {
      if (!aula) {
        return;
      }
      state.aulaId = Number(aula.id);
      state.alumnoId = null;
      state.selectedAlumnoObj = null;
      state.search = '';
      state.alumnoPage = 1;
      el.alumnoSearchInput.value = '';
      renderAulasSelect();
      setStage(1);
      await refreshAulaData();
    }
  });
});

el.btnPickAlumnoModal.addEventListener('click', () => {
  const cursos = Array.from(new Set(state.aulas.map((a) => a.curso).filter(Boolean))).sort();
  const paralelos = Array.from(new Set(state.aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  openSelectorModal({
    title: 'Buscar y seleccionar estudiante',
    searchPlaceholder: 'Buscar por nombres, apellidos, cédula, aula, curso o paralelo...',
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
    fetchItems: async ({ search, filters, page }) => {
      const p = new URLSearchParams({ allAulas: 'true', page: String(page), pageSize: '10' });
      if (search.trim()) {
        p.set('search', search.trim());
      }
      if (filters.curso) {
        p.set('curso', filters.curso);
      }
      if (filters.paralelo) {
        p.set('paralelo', filters.paralelo);
      }
      const res = await apiRequest(`/api/docente/alumnos?${p.toString()}`);
      return { items: res.data.alumnos || [], pagination: res.data.pagination };
    },
    renderItem: (al) => ({
      id: al.id,
      title: `${al.nombres} ${al.apellidos}`,
      subtitle: `C.I. ${al.cedula || '—'} · Aula ${al.aula_nombre || '—'}${al.aula_curso ? ` · ${al.aula_curso}${al.aula_paralelo ? ` "${al.aula_paralelo}"` : ''}` : ''}`,
      badge: `${al.edad} años`,
      badgeClass: 'badge badge-lavender'
    }),
    selectedId: state.alumnoId,
    onConfirm: async (al) => {
      if (al) {
        await openAlumnoFicha(al.id, al);
      }
    }
  });
});

const urlParams = new URLSearchParams(window.location.search);
const initialAulaId = urlParams.get('aulaId');
const initialAlumnoId = urlParams.get('alumnoId');

el.btnReintentarCarga.addEventListener('click', () => loadInitialModule(initialAulaId, initialAlumnoId));

(async () => {
  const user = await requireDocenteSession();
  if (!user) {
    return;
  }
  el.currentTimestampLabel.textContent = 'Fecha y hora automáticas del servidor al guardar';
  state.idempotencyKey = newRequestKey();
  await loadInitialModule(initialAulaId, initialAlumnoId);
})();
