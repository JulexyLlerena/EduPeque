import { apiRequest } from '../api.js';
import { requireRoleSession } from '../auth-guard.js';
import { resolvePath } from '../config.js';
import {
  clearElement,
  formatDateEs,
  hideBanner,
  showBanner
} from '../ui.js';

const state = {
  periodoLectivo: '',
  nivel: '',
  fechaInicio: '',
  fechaFin: '',
  catalogsLoaded: false,
  latestData: null
};

const el = {
  feedback: document.getElementById('deceFeedbackAlert'),
  filterPeriodo: document.getElementById('filterPeriodoSelect'),
  filterNivel: document.getElementById('filterNivelSelect'),
  filterFechaInicio: document.getElementById('filterFechaInicio'),
  filterFechaFin: document.getElementById('filterFechaFin'),
  btnLimpiarFiltros: document.getElementById('btnLimpiarFiltros'),
  btnExportarCsv: document.getElementById('btnExportarCsv'),
  btnImprimir: document.getElementById('btnImprimirReporte'),
  scopeLabel: document.getElementById('reporteScopeLabel'),
  kpiTotalCasos: document.getElementById('kpiTotalCasos'),
  kpiCasosActivos: document.getElementById('kpiCasosActivos'),
  kpiCasosActivosDetalle: document.getElementById('kpiCasosActivosDetalle'),
  kpiTasaCierre: document.getElementById('kpiTasaCierre'),
  kpiCerradosDetalle: document.getElementById('kpiCerradosDetalle'),
  kpiTotalObs: document.getElementById('kpiTotalObs'),
  kpiPromedioDetalle: document.getElementById('kpiPromedioDetalle'),
  estadoContainer: document.getElementById('estadoDistributionContainer'),
  categoriaContainer: document.getElementById('categoriaDistributionContainer'),
  aulasCountBadge: document.getElementById('aulasCountBadge'),
  aulasTableContainer: document.getElementById('reporteAulasTableContainer'),
  orientadoresContainer: document.getElementById('reporteOrientadoresContainer'),
  prioritariosContainer: document.getElementById('reportePrioritariosContainer')
};

function buildQueryParams() {
  const params = new URLSearchParams();
  if (state.periodoLectivo) {
    params.set('periodoLectivo', state.periodoLectivo);
  }
  if (state.nivel) {
    params.set('nivel', state.nivel);
  }
  if (state.fechaInicio) {
    params.set('fechaInicio', state.fechaInicio);
  }
  if (state.fechaFin) {
    params.set('fechaFin', state.fechaFin);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : '';
}

function populateStringSelect(selectEl, defaultLabel, values) {
  const current = selectEl.value;
  clearElement(selectEl);
  const first = document.createElement('option');
  first.value = '';
  first.textContent = defaultLabel;
  selectEl.appendChild(first);

  (values || []).forEach((value) => {
    const opt = document.createElement('option');
    opt.value = value;
    opt.textContent = value;
    selectEl.appendChild(opt);
  });

  if (current) {
    selectEl.value = current;
  }
}

function renderKpis(kpis) {
  const data = kpis || {};
  el.kpiTotalCasos.textContent = String(data.totalCasos || 0);
  el.kpiCasosActivos.textContent = String(data.casosActivos || 0);
  el.kpiCasosActivosDetalle.textContent =
    `${data.pendienteRevision || 0} pendientes · ${data.enAcompanamiento || 0} en acompañamiento`;
  el.kpiTasaCierre.textContent = `${data.tasaCierrePorcentaje || 0}%`;
  el.kpiCerradosDetalle.textContent = `${data.cerrados || 0} casos cerrados`;
  el.kpiTotalObs.textContent = String(data.totalObservaciones || 0);
  const avgTxt = data.promedioConductual !== null && data.promedioConductual !== undefined
    ? `Promedio último puntaje: ${Number(data.promedioConductual).toFixed(1)} / 5`
    : 'Observaciones registradas';
  el.kpiPromedioDetalle.textContent = avgTxt;
}

function createProgressBarRow(label, countText, percentage, fillClass = '') {
  const row = document.createElement('div');
  row.className = 'dece-bar-row';

  const header = document.createElement('div');
  header.className = 'dece-bar-header';
  const nameSpan = document.createElement('span');
  nameSpan.textContent = label;
  const valSpan = document.createElement('span');
  valSpan.textContent = countText;
  header.appendChild(nameSpan);
  header.appendChild(valSpan);

  const track = document.createElement('div');
  track.className = 'dece-bar-track';
  const fill = document.createElement('div');
  fill.className = `dece-bar-fill ${fillClass}`.trim();
  const clamped = Math.max(0, Math.min(100, percentage));
  fill.style.width = `${clamped}%`;
  track.appendChild(fill);

  row.appendChild(header);
  row.appendChild(track);
  return row;
}

function renderEstadoDistribution(kpis) {
  clearElement(el.estadoContainer);
  const total = Number(kpis?.totalCasos || 0);
  const rows = [
    {
      label: 'Pendiente de revisión',
      count: Number(kpis?.pendienteRevision || 0),
      fillClass: 'dece-bar-fill-warning'
    },
    {
      label: 'En acompañamiento',
      count: Number(kpis?.enAcompanamiento || 0),
      fillClass: 'dece-bar-fill-mint'
    },
    {
      label: 'Cerrado',
      count: Number(kpis?.cerrados || 0),
      fillClass: 'dece-bar-fill-neutral'
    }
  ];

  rows.forEach((item) => {
    const pct = total > 0 ? Math.round((item.count / total) * 100) : 0;
    el.estadoContainer.appendChild(
      createProgressBarRow(item.label, `${item.count} (${pct}%)`, pct, item.fillClass)
    );
  });
}

function renderCategoriaDistribution(categorias) {
  clearElement(el.categoriaContainer);
  const list = categorias || [];
  if (list.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.textContent = 'Sin categorías conductuales registradas.';
    el.categoriaContainer.appendChild(p);
    return;
  }

  const maxCount = Math.max(...list.map((c) => Number(c.total_registros_derivados || 0)), 1);
  list.forEach((cat) => {
    const count = Number(cat.total_registros_derivados || 0);
    const pct = Math.round((count / maxCount) * 100);
    const avgTxt = cat.promedio_puntaje !== null && cat.promedio_puntaje !== undefined
      ? ` · prom. ${Number(cat.promedio_puntaje).toFixed(1)}`
      : '';
    el.categoriaContainer.appendChild(
      createProgressBarRow(
        cat.categoria_nombre,
        `${count} reg. (${cat.alumnos_unicos || 0} alum.${avgTxt})`,
        pct
      )
    );
  });
}

function createTableElement(headers, rowBuilder, rows) {
  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';

  const thead = document.createElement('thead');
  const headTr = document.createElement('tr');
  headers.forEach((title) => {
    const th = document.createElement('th');
    th.textContent = title;
    headTr.appendChild(th);
  });
  thead.appendChild(headTr);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  rows.forEach((row) => {
    tbody.appendChild(rowBuilder(row));
  });
  table.appendChild(tbody);
  wrap.appendChild(table);
  return wrap;
}

function renderAulasTable(porAula) {
  clearElement(el.aulasTableContainer);
  const rows = porAula || [];
  el.aulasCountBadge.textContent = `${rows.length} ${rows.length === 1 ? 'aula' : 'aulas'}`;

  if (rows.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.textContent = 'No hay aulas activas que coincidan con los filtros seleccionados.';
    el.aulasTableContainer.appendChild(p);
    return;
  }

  const headers = [
    'AULA',
    'NIVEL',
    'PERIODO',
    'TOTAL CASOS',
    'PENDIENTES',
    'EN ACOMP.',
    'CERRADOS',
    'OBSERVACIONES',
    'PROMEDIO'
  ];

  const tableWrap = createTableElement(
    headers,
    (row) => {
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
        String(row.total_observaciones || 0),
        avg
      ].forEach((val, idx) => {
        const td = document.createElement('td');
        if (idx === 0) {
          td.style.fontWeight = '700';
        }
        td.textContent = val;
        tr.appendChild(td);
      });
      return tr;
    },
    rows
  );

  el.aulasTableContainer.appendChild(tableWrap);
}

function renderOrientadoresTable(orientadores) {
  clearElement(el.orientadoresContainer);
  const rows = orientadores || [];
  if (rows.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.textContent = 'Sin personal DECE activo registrado.';
    el.orientadoresContainer.appendChild(p);
    return;
  }

  const tableWrap = createTableElement(
    ['PROFESIONAL', 'CARGO', 'CASOS', 'OBS.', 'PRÓX. PASO'],
    (row) => {
      const tr = document.createElement('tr');
      [
        row.nombre_completo,
        row.cargo,
        String(row.casos_atendidos || 0),
        String(row.total_observaciones || 0),
        String(row.con_proximo_paso || 0)
      ].forEach((val, idx) => {
        const td = document.createElement('td');
        if (idx === 0) {
          td.style.fontWeight = '700';
        }
        td.textContent = val;
        tr.appendChild(td);
      });
      return tr;
    },
    rows
  );

  el.orientadoresContainer.appendChild(tableWrap);
}

function renderCasosPrioritarios(casos) {
  clearElement(el.prioritariosContainer);
  const rows = casos || [];
  if (rows.length === 0) {
    const p = document.createElement('p');
    p.className = 'text-secondary';
    p.textContent = 'No existen casos pendientes de revisión en el filtro actual.';
    el.prioritariosContainer.appendChild(p);
    return;
  }

  const tableWrap = createTableElement(
    ['ESTUDIANTE', 'AULA', 'APERTURA', 'MARCADOS', 'ACCIÓN'],
    (row) => {
      const tr = document.createElement('tr');
      const tdName = document.createElement('td');
      tdName.style.fontWeight = '700';
      tdName.textContent = `${row.alumno_nombres} ${row.alumno_apellidos}`;

      const tdAula = document.createElement('td');
      tdAula.textContent = row.aula_nombre;

      const tdFecha = document.createElement('td');
      tdFecha.textContent = formatDateEs(row.fecha_apertura);

      const tdCount = document.createElement('td');
      tdCount.textContent = String(row.total_registros_marcados || 0);

      const tdAction = document.createElement('td');
      const link = document.createElement('a');
      link.href = resolvePath(`/pages/dece/seguimiento.html?casoId=${row.id}`);
      link.className = 'btn btn-secondary btn-sm';
      link.textContent = 'Atender';
      tdAction.appendChild(link);

      tr.appendChild(tdName);
      tr.appendChild(tdAula);
      tr.appendChild(tdFecha);
      tr.appendChild(tdCount);
      tr.appendChild(tdAction);
      return tr;
    },
    rows
  );

  el.prioritariosContainer.appendChild(tableWrap);
}

function updateScopeLabel() {
  const parts = [];
  parts.push(state.periodoLectivo ? `Periodo ${state.periodoLectivo}` : 'Todos los periodos');
  parts.push(state.nivel ? `Nivel ${state.nivel}` : 'Todos los niveles');
  if (state.fechaInicio || state.fechaFin) {
    parts.push(`Rango: ${state.fechaInicio || '...'} a ${state.fechaFin || '...'}`);
  }
  el.scopeLabel.textContent = parts.join(' · ');
}

function escapeCsvCell(value) {
  const text = String(value === null || value === undefined ? '' : value);
  return `"${text.replace(/"/g, '""')}"`;
}

function exportCsv() {
  const rows = state.latestData?.porAula || [];
  if (rows.length === 0) {
    showBanner(el.feedback, 'error', 'No hay filas de aulas para exportar en el filtro actual.');
    return;
  }

  const headers = [
    'Aula',
    'Nivel',
    'Periodo Lectivo',
    'Total Casos',
    'Pendientes Revision',
    'En Acompanamiento',
    'Cerrados',
    'Total Observaciones',
    'Promedio Puntaje'
  ];

  const lines = [headers.map(escapeCsvCell).join(',')];
  rows.forEach((row) => {
    lines.push([
      row.aula_nombre,
      row.aula_nivel,
      row.periodo_lectivo,
      row.total_casos || 0,
      row.pendientes_revision || 0,
      row.en_acompanamiento || 0,
      row.cerrados || 0,
      row.total_observaciones || 0,
      row.promedio_puntaje !== null && row.promedio_puntaje !== undefined ? row.promedio_puntaje : ''
    ].map(escapeCsvCell).join(','));
  });

  const csvContent = `\uFEFF${lines.join('\r\n')}`;
  const link = document.createElement('a');
  link.href = `data:text/csv;charset=utf-8,${encodeURIComponent(csvContent)}`;
  link.download = `reporte-dece-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

async function loadResumen() {
  hideBanner(el.feedback);
  updateScopeLabel();
  try {
    const res = await apiRequest(`/api/dece/reportes/resumen${buildQueryParams()}`);
    const data = res.data || {};
    state.latestData = data;

    if (!state.catalogsLoaded) {
      populateStringSelect(el.filterPeriodo, 'Todos los periodos', data.catalogos?.periodos);
      populateStringSelect(el.filterNivel, 'Todos los niveles', data.catalogos?.niveles);
      state.catalogsLoaded = true;
    }

    renderKpis(data.kpis);
    renderEstadoDistribution(data.kpis);
    renderCategoriaDistribution(data.porCategoria);
    renderAulasTable(data.porAula);
    renderOrientadoresTable(data.porOrientador);
    renderCasosPrioritarios(data.casosPrioritarios);
  } catch (error) {
    showBanner(el.feedback, 'error', error.message || 'No se pudo cargar el módulo de reportes DECE.');
  }
}

function resetFilters() {
  state.periodoLectivo = '';
  state.nivel = '';
  state.fechaInicio = '';
  state.fechaFin = '';
  el.filterPeriodo.value = '';
  el.filterNivel.value = '';
  el.filterFechaInicio.value = '';
  el.filterFechaFin.value = '';
  loadResumen();
}

function bindEvents() {
  el.filterPeriodo.addEventListener('change', () => {
    state.periodoLectivo = el.filterPeriodo.value;
    loadResumen();
  });
  el.filterNivel.addEventListener('change', () => {
    state.nivel = el.filterNivel.value;
    loadResumen();
  });
  el.filterFechaInicio.addEventListener('change', () => {
    state.fechaInicio = el.filterFechaInicio.value;
    loadResumen();
  });
  el.filterFechaFin.addEventListener('change', () => {
    state.fechaFin = el.filterFechaFin.value;
    loadResumen();
  });
  el.btnLimpiarFiltros.addEventListener('click', resetFilters);
  el.btnExportarCsv.addEventListener('click', exportCsv);
  el.btnImprimir.addEventListener('click', () => {
    window.print();
  });
}

(async () => {
  const user = await requireRoleSession({ allowedRoles: ['DECE'] });
  if (!user) {
    return;
  }
  bindEvents();
  await loadResumen();
})();
