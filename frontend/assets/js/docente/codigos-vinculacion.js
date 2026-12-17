import { apiRequest } from '../api.js';
import { requireDocenteSession } from '../auth-guard.js';
import { openSelectorModal } from '../selector-modal.js';
import {
  clearElement,
  formatDateTimeEs,
  showBanner,
  hideBanner
} from '../ui.js';

const state = {
  aulas: [],
  selectedAlumno: null,
  search: '',
  estado: '',
  page: 1
};

const codigosAlert = document.getElementById('codigosAlert');
const alumnoCodigoId = document.getElementById('alumnoCodigoId');
const alumnoCodigoBox = document.getElementById('alumnoCodigoBox');
const alumnoCodigoLabel = document.getElementById('alumnoCodigoLabel');
const alumnoCodigoSub = document.getElementById('alumnoCodigoSub');
const btnPickAlumnoCodigo = document.getElementById('btnPickAlumnoCodigo');
const diasVigenciaInput = document.getElementById('diasVigenciaInput');
const generarCodigoForm = document.getElementById('generarCodigoForm');
const validarCodigoForm = document.getElementById('validarCodigoForm');
const validarCodigoInput = document.getElementById('validarCodigoInput');
const validacionResultado = document.getElementById('validacionResultado');
const codigosSearchInput = document.getElementById('codigosSearchInput');
const codigosEstadoFilter = document.getElementById('codigosEstadoFilter');
const codigosTableContainer = document.getElementById('codigosTableContainer');
const codigosPaginationBar = document.getElementById('codigosPaginationBar');
const codigosPaginationInfo = document.getElementById('codigosPaginationInfo');
const codigosPaginationPages = document.getElementById('codigosPaginationPages');
const btnGenerarCodigo = document.getElementById('btnGenerarCodigo');
const btnValidarCodigo = document.getElementById('btnValidarCodigo');

function getBadgeClass(estado) {
  if (estado === 'ACTIVO') {
    return 'badge-mint';
  }
  if (estado === 'USADO') {
    return 'badge-lavender';
  }
  if (estado === 'VENCIDO') {
    return 'badge-yellow';
  }
  return 'badge-error';
}

function updateSelectedAlumnoDisplay(al) {
  state.selectedAlumno = al || null;
  alumnoCodigoId.value = al ? String(al.id) : '';
  if (al) {
    alumnoCodigoLabel.textContent = `${al.nombres} ${al.apellidos}`;
    const cedTxt = al.cedula ? `C.I. ${al.cedula} · ` : '';
    const aulaTxt = al.aula_nombre
      ? `Aula ${al.aula_nombre}${al.aula_curso ? ` · ${al.aula_curso}${al.aula_paralelo ? ` "${al.aula_paralelo}"` : ''}` : ''}`
      : 'Sin aula';
    alumnoCodigoSub.textContent = `${cedTxt}${aulaTxt}`;
  } else {
    alumnoCodigoLabel.textContent = 'Todavía no hay alumnos registrados';
    alumnoCodigoSub.textContent = 'Sin alumnos disponibles';
  }
}

function renderPagination(pagination, itemsCount) {
  clearElement(codigosPaginationPages);
  if (!pagination || pagination.total === 0) {
    codigosPaginationBar.classList.add('hidden');
    return;
  }

  codigosPaginationBar.classList.remove('hidden');
  codigosPaginationInfo.textContent = `Mostrando ${itemsCount} de ${pagination.total} códigos · Página ${pagination.page} de ${pagination.totalPages}`;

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
      loadCodigos();
    });
    codigosPaginationPages.appendChild(prevBtn);
  }

  const start = Math.max(1, pagination.page - 2);
  const end = Math.min(pagination.totalPages, start + 4);
  for (let p = start; p <= end; p += 1) {
    const pBtn = document.createElement('button');
    pBtn.type = 'button';
    pBtn.className = `page-btn${p === pagination.page ? ' active' : ''}`;
    pBtn.textContent = String(p);
    pBtn.addEventListener('click', () => {
      state.page = p;
      loadCodigos();
    });
    codigosPaginationPages.appendChild(pBtn);
  }

  if (pagination.page < pagination.totalPages) {
    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'page-btn';
    nextBtn.textContent = 'Siguiente →';
    nextBtn.addEventListener('click', () => {
      state.page = pagination.page + 1;
      loadCodigos();
    });
    codigosPaginationPages.appendChild(nextBtn);
  }
}

function renderCodigosTable(codigos, pagination) {
  clearElement(codigosTableContainer);

  if (!codigos || codigos.length === 0) {
    codigosPaginationBar.classList.add('hidden');
    const box = document.createElement('div');
    box.className = 'empty-state';
    const h3 = document.createElement('h3');
    h3.textContent = state.search || state.estado
      ? 'Sin códigos para los filtros actuales'
      : 'Aún no hay códigos de vinculación';
    const p = document.createElement('p');
    p.textContent = state.search || state.estado
      ? 'Prueba con otro código, nombre, cédula o estado.'
      : 'Genera el primer código para que un representante vincule a su hijo.';
    box.appendChild(h3);
    box.appendChild(p);
    codigosTableContainer.appendChild(box);
    return;
  }

  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';

  const thead = document.createElement('thead');
  const headRow = document.createElement('tr');
  ['CÓDIGO', 'ALUMNO', 'ESTADO', 'VIGENCIA', 'ACCIÓN'].forEach((text) => {
    const th = document.createElement('th');
    th.textContent = text;
    headRow.appendChild(th);
  });
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  codigos.forEach((item) => {
    const tr = document.createElement('tr');

    const tdCode = document.createElement('td');
    const codeSpan = document.createElement('span');
    codeSpan.className = 'code-badge-mono';
    codeSpan.textContent = item.codigo;
    tdCode.appendChild(codeSpan);

    const tdAlumno = document.createElement('td');
    const nomDiv = document.createElement('div');
    nomDiv.style.fontWeight = '700';
    nomDiv.textContent = item.alumno_nombre;
    const subDiv = document.createElement('div');
    subDiv.className = 'student-meta-sub';
    const cedTxt = item.alumno_cedula ? `C.I. ${item.alumno_cedula} · ` : '';
    const aulaTxt = item.aula_nombre
      ? `Aula ${item.aula_nombre}${item.aula_curso ? ` · ${item.aula_curso}${item.aula_paralelo ? ` "${item.aula_paralelo}"` : ''}` : ''}`
      : 'Sin aula';
    subDiv.textContent = `${cedTxt}${aulaTxt}`;
    tdAlumno.appendChild(nomDiv);
    tdAlumno.appendChild(subDiv);

    const tdEstado = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = `badge ${getBadgeClass(item.estado)}`;
    badge.textContent = item.estado;
    tdEstado.appendChild(badge);

    const tdVigencia = document.createElement('td');
    tdVigencia.textContent = formatDateTimeEs(item.fecha_expiracion);

    const tdAccion = document.createElement('td');
    if (item.estado === 'ACTIVO') {
      const revokeBtn = document.createElement('button');
      revokeBtn.type = 'button';
      revokeBtn.className = 'btn btn-danger-outline btn-sm';
      revokeBtn.textContent = 'Revocar';
      revokeBtn.addEventListener('click', async () => {
        try {
          await apiRequest(`/api/docente/codigos/${encodeURIComponent(item.id)}/revocar`, {
            method: 'PATCH'
          });
          showBanner(codigosAlert, 'success', `Código ${item.codigo} revocado.`);
          await loadCodigos();
        } catch (error) {
          showBanner(codigosAlert, 'error', error.message);
        }
      });
      tdAccion.appendChild(revokeBtn);
    } else {
      tdAccion.textContent = '-';
    }

    tr.appendChild(tdCode);
    tr.appendChild(tdAlumno);
    tr.appendChild(tdEstado);
    tr.appendChild(tdVigencia);
    tr.appendChild(tdAccion);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  wrap.appendChild(table);
  codigosTableContainer.appendChild(wrap);
  renderPagination(pagination, codigos.length);
}

async function loadCodigos() {
  try {
    const p = new URLSearchParams({ page: String(state.page), pageSize: '10' });
    if (state.search) {
      p.set('search', state.search);
    }
    if (state.estado) {
      p.set('estado', state.estado);
    }
    const res = await apiRequest(`/api/docente/codigos?${p.toString()}`);
    renderCodigosTable(res.data.codigos || [], res.data.pagination || null);
  } catch (error) {
    showBanner(codigosAlert, 'error', error.message);
  }
}

btnPickAlumnoCodigo.addEventListener('click', () => {
  const cursos = Array.from(new Set(state.aulas.map((a) => a.curso).filter(Boolean))).sort();
  const paralelos = Array.from(new Set(state.aulas.map((a) => a.paralelo).filter(Boolean))).sort();
  openSelectorModal({
    title: 'Seleccionar alumno para generar código',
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
    selectedId: alumnoCodigoId.value || null,
    selectedItem: state.selectedAlumno,
    onConfirm: (al) => {
      if (al) {
        alumnoCodigoBox.classList.remove('is-invalid');
        updateSelectedAlumnoDisplay(al);
      }
    }
  });
});

let codigosSearchTimer = null;
codigosSearchInput.addEventListener('input', () => {
  clearTimeout(codigosSearchTimer);
  codigosSearchTimer = setTimeout(() => {
    state.search = codigosSearchInput.value.trim();
    state.page = 1;
    loadCodigos();
  }, 250);
});

codigosEstadoFilter.addEventListener('change', () => {
  state.estado = codigosEstadoFilter.value;
  state.page = 1;
  loadCodigos();
});

diasVigenciaInput.addEventListener('input', () => {
  const days = Number(diasVigenciaInput.value);
  if (Number.isInteger(days) && days >= 1 && days <= 90) {
    diasVigenciaInput.classList.remove('is-invalid');
  }
});

validarCodigoInput.addEventListener('input', () => {
  validarCodigoInput.value = validarCodigoInput.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 8);
  if (/^[A-Z0-9]{8}$/.test(validarCodigoInput.value)) {
    validarCodigoInput.classList.remove('is-invalid');
  }
});

generarCodigoForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(codigosAlert);

  const alumnoId = Number(alumnoCodigoId.value);
  const diasVigenciaRaw = diasVigenciaInput.value.trim();
  const diasVigencia = Number(diasVigenciaRaw);

  if (!alumnoId) {
    alumnoCodigoBox.classList.add('is-invalid');
    showBanner(codigosAlert, 'warning', 'Selecciona un alumno para generar el código.');
    return;
  }
  alumnoCodigoBox.classList.remove('is-invalid');

  if (!diasVigenciaRaw || !Number.isInteger(diasVigencia) || diasVigencia < 1 || diasVigencia > 90) {
    diasVigenciaInput.classList.add('is-invalid');
    showBanner(codigosAlert, 'error', 'La vigencia debe ser un número entero entre 1 y 90 días.');
    return;
  }
  diasVigenciaInput.classList.remove('is-invalid');

  if (btnGenerarCodigo) {
    btnGenerarCodigo.disabled = true;
  }

  try {
    const res = await apiRequest('/api/docente/codigos', {
      method: 'POST',
      body: JSON.stringify({ alumnoId, diasVigencia })
    });
    showBanner(
      codigosAlert,
      'success',
      `Código generado para ${res.data.alumnoNombre}: ${res.data.codigo}`
    );
    state.page = 1;
    await loadCodigos();
  } catch (error) {
    showBanner(codigosAlert, 'error', error.message);
  } finally {
    if (btnGenerarCodigo) {
      btnGenerarCodigo.disabled = false;
    }
  }
});

validarCodigoForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(validacionResultado);

  const codigo = validarCodigoInput.value.trim().toUpperCase();
  if (!/^[A-Z0-9]{8}$/.test(codigo)) {
    validarCodigoInput.classList.add('is-invalid');
    showBanner(validacionResultado, 'error', 'Ingresa un código de exactamente 8 caracteres alfanuméricos.');
    return;
  }
  validarCodigoInput.classList.remove('is-invalid');

  if (btnValidarCodigo) {
    btnValidarCodigo.disabled = true;
  }

  try {
    const res = await apiRequest(`/api/docente/codigos/validar/${encodeURIComponent(codigo)}`);
    showBanner(
      validacionResultado,
      'success',
      `Código válido para ${res.data.alumnoNombre}. Vigente hasta ${formatDateTimeEs(res.data.fechaExpiracion)}.`
    );
  } catch (error) {
    showBanner(validacionResultado, 'error', error.message);
  } finally {
    if (btnValidarCodigo) {
      btnValidarCodigo.disabled = false;
    }
  }
});

(async () => {
  const user = await requireDocenteSession();
  if (!user) {
    return;
  }

  try {
    const alumRes = await apiRequest('/api/docente/alumnos?allAulas=true&page=1&pageSize=12');
    state.aulas = alumRes.data.aulas || [];
    const alumnos = alumRes.data.alumnos || [];

    if (alumnos.length > 0) {
      updateSelectedAlumnoDisplay(alumnos[0]);
    } else {
      updateSelectedAlumnoDisplay(null);
      btnPickAlumnoCodigo.disabled = true;
    }

    await loadCodigos();
  } catch (error) {
    showBanner(codigosAlert, 'error', error.message);
  }
})();
