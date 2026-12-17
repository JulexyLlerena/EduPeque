import { apiRequest } from '../api.js';
import { requireDocenteSession } from '../auth-guard.js';
import { resolvePath } from '../config.js';
import { openSelectorModal } from '../selector-modal.js';
import {
  clearElement,
  formatDateTimeEs,
  getAvatarPath,
  showBanner,
  hideBanner
} from '../ui.js';

const state = {
  aulas: [],
  alumnos: [],
  alumnoId: null,
  fechaInicio: '',
  fechaFin: '',
  categoriaId: '',
  page: 1
};

const ESTADO_BADGES = {
  DESTACADO: { text: 'Estado: Destacado', cls: 'badge badge-mint' },
  ADECUADO: { text: 'Estado: Adecuado', cls: 'badge badge-lavender' },
  EN_OBSERVACION: { text: 'Estado: En observación', cls: 'badge badge-yellow' },
  REQUIERE_APOYO: { text: 'Estado: Requiere apoyo', cls: 'badge badge-error' }
};

const historialAlert = document.getElementById('historialAlert');
const alumnoSelectedName = document.getElementById('alumnoSelectedName');
const btnPickHistorialAlumno = document.getElementById('btnPickHistorialAlumno');
const studentAvatar = document.getElementById('studentAvatar');
const studentMeta = document.getElementById('studentMeta');
const studentEstadoConductaBadge = document.getElementById('studentEstadoConductaBadge');
const studentStatusBadge = document.getElementById('studentStatusBadge');
const topbarContext = document.getElementById('topbarContext');
const btnNuevoRegistro = document.getElementById('btnNuevoRegistro');
const kpiTotal = document.getElementById('kpiTotal');
const kpiPromedio = document.getElementById('kpiPromedio');
const kpiSeguimiento = document.getElementById('kpiSeguimiento');
const fechaInicioInput = document.getElementById('fechaInicioInput');
const fechaFinInput = document.getElementById('fechaFinInput');
const categoriaFilterSelect = document.getElementById('categoriaFilterSelect');
const btnLimpiarFiltros = document.getElementById('btnLimpiarFiltros');
const historialTableContainer = document.getElementById('historialTableContainer');
const paginationBar = document.getElementById('paginationBar');
const paginationInfo = document.getElementById('paginationInfo');
const paginationPages = document.getElementById('paginationPages');

function renderEmptyHistory(message) {
  clearElement(historialTableContainer);
  paginationBar.classList.add('hidden');
  const box = document.createElement('div');
  box.className = 'empty-state';
  const h3 = document.createElement('h3');
  h3.textContent = 'Aún no existen registros de conducta';
  const p = document.createElement('p');
  p.textContent = message;
  box.appendChild(h3);
  box.appendChild(p);
  historialTableContainer.appendChild(box);
}

function renderTable(registros) {
  clearElement(historialTableContainer);
  clearElement(paginationPages);

  if (!registros.items || registros.items.length === 0) {
    const hasFilters = Boolean(state.fechaInicio || state.fechaFin || state.categoriaId);
    renderEmptyHistory(
      hasFilters
        ? 'No se encontraron registros con los filtros aplicados.'
        : 'Cuando registres observaciones para este alumno, aparecerán ordenadas aquí.'
    );
    return;
  }

  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';

  const thead = document.createElement('thead');
  const headerRow = document.createElement('tr');
  ['FECHA Y HORA', 'AULA', 'CATEGORÍA', 'OBSERVACIÓN', 'PUNTAJE', 'ESTADO'].forEach((label) => {
    const th = document.createElement('th');
    th.textContent = label;
    headerRow.appendChild(th);
  });
  thead.appendChild(headerRow);
  table.appendChild(thead);

  const todayKey = new Date().toISOString().slice(0, 10);
  const tbody = document.createElement('tbody');
  registros.items.forEach((item) => {
    const tr = document.createElement('tr');

    const tdFecha = document.createElement('td');
    tdFecha.style.whiteSpace = 'nowrap';
    const fechaText = document.createElement('div');
    fechaText.textContent = formatDateTimeEs(item.fecha_registro);
    const fechaKey = String(item.fecha_registro || '').slice(0, 10);
    const timeTag = document.createElement('span');
    timeTag.className = fechaKey === todayKey ? 'badge badge-mint' : 'badge badge-lavender';
    timeTag.style.marginTop = '4px';
    timeTag.textContent = fechaKey === todayKey ? 'Reciente' : 'Anterior';
    tdFecha.appendChild(fechaText);
    tdFecha.appendChild(timeTag);

    const tdAula = document.createElement('td');
    const cpTxt = item.aula_curso
      ? `${item.aula_curso}${item.aula_paralelo ? ` "${item.aula_paralelo}"` : ''}`
      : '';
    tdAula.textContent = item.aula_nombre
      ? `Aula ${item.aula_nombre}${cpTxt ? ` · ${cpTxt}` : ''}`
      : '—';

    const tdCategoria = document.createElement('td');
    const catName = document.createElement('div');
    catName.style.fontWeight = '700';
    catName.textContent = item.categoria_nombre;
    tdCategoria.appendChild(catName);
    if (item.sesion_evaluacion_id) {
      const sesBadge = document.createElement('span');
      sesBadge.className = 'badge badge-lavender';
      sesBadge.style.marginTop = '4px';
      sesBadge.textContent = 'Evaluación integral';
      tdCategoria.appendChild(sesBadge);
    }

    const tdObs = document.createElement('td');
    tdObs.className = 'td-observacion';
    tdObs.textContent = item.observacion;

    const tdPuntaje = document.createElement('td');
    tdPuntaje.style.fontWeight = '700';
    tdPuntaje.style.whiteSpace = 'nowrap';
    const pBadge = document.createElement('span');
    pBadge.className = item.puntaje >= 4 ? 'score-badge score-badge-high' : item.puntaje >= 3 ? 'score-badge score-badge-mid' : 'score-badge score-badge-low';
    pBadge.textContent = `${item.puntaje} / 5`;
    tdPuntaje.appendChild(pBadge);

    const tdEstado = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = item.requiere_seguimiento_dece ? 'badge badge-yellow' : 'badge badge-mint';
    badge.textContent = item.requiere_seguimiento_dece ? 'Seguimiento DECE' : 'Registrado';
    tdEstado.appendChild(badge);

    tr.appendChild(tdFecha);
    tr.appendChild(tdAula);
    tr.appendChild(tdCategoria);
    tr.appendChild(tdObs);
    tr.appendChild(tdPuntaje);
    tr.appendChild(tdEstado);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  wrap.appendChild(table);
  historialTableContainer.appendChild(wrap);

  paginationBar.classList.remove('hidden');
  paginationInfo.textContent = `Mostrando ${registros.items.length} de ${registros.total} registros · Más recientes primero`;

  if (registros.page > 1) {
    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'page-btn';
    prevBtn.textContent = '← Anterior';
    prevBtn.addEventListener('click', () => {
      state.page = registros.page - 1;
      loadHistorial();
    });
    paginationPages.appendChild(prevBtn);
  }

  for (let p = 1; p <= registros.totalPages; p += 1) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `page-btn${p === registros.page ? ' active' : ''}`;
    btn.textContent = String(p);
    btn.addEventListener('click', () => {
      state.page = p;
      loadHistorial();
    });
    paginationPages.appendChild(btn);
  }

  if (registros.page < registros.totalPages) {
    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'page-btn';
    nextBtn.textContent = 'Siguiente →';
    nextBtn.addEventListener('click', () => {
      state.page = registros.page + 1;
      loadHistorial();
    });
    paginationPages.appendChild(nextBtn);
  }
}

async function loadHistorial() {
  hideBanner(historialAlert);
  if (!state.alumnoId) {
    alumnoSelectedName.textContent = 'Sin alumnos disponibles';
    renderEmptyHistory('Todavía no hay alumnos asignados para consultar historial.');
    return;
  }

  btnNuevoRegistro.href = resolvePath(`/pages/docente/registrar-conducta.html?alumnoId=${encodeURIComponent(state.alumnoId)}`);

  const params = new URLSearchParams();
  if (state.fechaInicio) {
    params.set('fechaInicio', state.fechaInicio);
  }
  if (state.fechaFin) {
    params.set('fechaFin', state.fechaFin);
  }
  if (state.categoriaId) {
    params.set('categoriaId', state.categoriaId);
  }
  params.set('page', String(state.page));

  try {
    const res = await apiRequest(`/api/docente/alumnos/${encodeURIComponent(state.alumnoId)}/historial?${params.toString()}`);
    const { alumno, kpis, registros } = res.data;

    studentAvatar.src = getAvatarPath(alumno.avatar_codigo);
    alumnoSelectedName.textContent = `${alumno.nombres} ${alumno.apellidos}`;
    const cedTxt = alumno.cedula ? `C.I. ${alumno.cedula} · ` : '';
    const cursoTxt = alumno.aula_curso
      ? `${alumno.aula_curso}${alumno.aula_paralelo ? ` "${alumno.aula_paralelo}"` : ''}`
      : (alumno.aula_nivel || '-');
    const aulaTxt = alumno.aula_nombre ? `Aula ${alumno.aula_nombre}` : 'Sin aula';
    studentMeta.textContent = `${cedTxt}${aulaTxt} · ${cursoTxt} · ${alumno.edad} años`;
    topbarContext.textContent = `Docentes / ${aulaTxt} · ${cursoTxt}`;

    if (studentEstadoConductaBadge) {
      const est = ESTADO_BADGES[alumno.estado_conducta_actual] || {
        text: 'Estado: Sin asignar',
        cls: 'badge badge-lavender'
      };
      studentEstadoConductaBadge.className = est.cls;
      studentEstadoConductaBadge.textContent = est.text;
    }

    studentStatusBadge.classList.remove('hidden');
    studentStatusBadge.className = alumno.en_seguimiento ? 'badge badge-yellow' : 'badge badge-mint';
    studentStatusBadge.textContent = alumno.en_seguimiento ? 'En seguimiento' : 'Sin novedades';

    kpiTotal.textContent = String(kpis.registrosTotales);
    kpiPromedio.textContent = `${String(kpis.promedioPeriodo.toFixed(1)).replace('.', ',')} / 5`;
    kpiSeguimiento.textContent = String(kpis.registrosConSeguimiento);

    renderTable(registros);
  } catch (error) {
    showBanner(historialAlert, 'error', error.message);
  }
}

btnPickHistorialAlumno.addEventListener('click', () => {
  const cursos = Array.from(new Set(state.aulas.map((a) => a.curso).filter(Boolean))).sort();
  const paralelos = Array.from(new Set(state.aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  openSelectorModal({
    title: 'Seleccionar alumno para ver historial',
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
      badge: `${al.total_registros || 0} reg.`,
      badgeClass: 'badge badge-lavender'
    }),
    selectedId: state.alumnoId,
    onConfirm: (al) => {
      if (al) {
        state.alumnoId = Number(al.id);
        state.page = 1;
        loadHistorial();
      }
    }
  });
});

[fechaInicioInput, fechaFinInput, categoriaFilterSelect].forEach((el) => {
  el.addEventListener('change', () => {
    const inicio = fechaInicioInput.value;
    const fin = fechaFinInput.value;
    if (inicio && fin && inicio > fin) {
      fechaInicioInput.classList.add('is-invalid');
      fechaFinInput.classList.add('is-invalid');
      showBanner(historialAlert, 'error', 'La fecha "Desde" no puede ser posterior a la fecha "Hasta".');
      return;
    }
    fechaInicioInput.classList.remove('is-invalid');
    fechaFinInput.classList.remove('is-invalid');
    state.fechaInicio = inicio;
    state.fechaFin = fin;
    state.categoriaId = categoriaFilterSelect.value;
    state.page = 1;
    loadHistorial();
  });
});

btnLimpiarFiltros.addEventListener('click', () => {
  fechaInicioInput.value = '';
  fechaFinInput.value = '';
  categoriaFilterSelect.value = '';
  fechaInicioInput.classList.remove('is-invalid');
  fechaFinInput.classList.remove('is-invalid');
  state.fechaInicio = '';
  state.fechaFin = '';
  state.categoriaId = '';
  state.page = 1;
  loadHistorial();
});

(async () => {
  const user = await requireDocenteSession();
  if (!user) {
    return;
  }

  const urlParams = new URLSearchParams(window.location.search);
  const alumnoIdParam = urlParams.get('alumnoId');

  try {
    const [catRes, alumRes] = await Promise.all([
      apiRequest('/api/docente/categorias'),
      apiRequest('/api/docente/alumnos?allAulas=true&page=1&pageSize=12')
    ]);

    (catRes.data.categorias || []).forEach((cat) => {
      const opt = document.createElement('option');
      opt.value = String(cat.id);
      opt.textContent = cat.nombre;
      categoriaFilterSelect.appendChild(opt);
    });

    state.aulas = alumRes.data.aulas || [];
    state.alumnos = alumRes.data.alumnos || [];

    if (alumnoIdParam) {
      state.alumnoId = Number(alumnoIdParam);
    } else if (state.alumnos.length > 0) {
      state.alumnoId = state.alumnos[0].id;
    } else {
      btnPickHistorialAlumno.disabled = true;
    }

    await loadHistorial();
  } catch (error) {
    showBanner(historialAlert, 'error', error.message);
  }
})();
