import { apiRequest } from '../api.js';
import { requireDocenteSession } from '../auth-guard.js';
import { openSelectorModal } from '../selector-modal.js';
import { clearElement, showBanner, hideBanner } from '../ui.js';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const AULA_CODE_REGEX = /^\d{1,10}$/;

function isValidEcCedula(value) {
  if (!value) {
    return true;
  }
  const cleaned = value.trim();
  if (!cleaned) {
    return true;
  }
  if (!/^\d{10}$/.test(cleaned)) {
    return false;
  }
  const prov = Number(cleaned.slice(0, 2));
  if (!((prov >= 1 && prov <= 24) || prov === 30)) {
    return false;
  }
  if (Number(cleaned[2]) >= 6) {
    return false;
  }
  let total = 0;
  for (let i = 0; i < 9; i += 1) {
    let dig = Number(cleaned[i]);
    if (i % 2 === 0) {
      dig *= 2;
      if (dig >= 10) {
        dig -= 9;
      }
    }
    total += dig;
  }
  const check = (10 - (total % 10)) % 10;
  return check === Number(cleaned[9]);
}

const state = {
  filtros: { niveles: [], cursos: [], paralelos: [], periodos: [] },
  activeAulasCatalog: [],
  activeDocentesCatalog: [],
  aulas: { items: [], page: 1, search: '', curso: '', paralelo: '', activa: '', pagination: { total: 0, totalPages: 1 } },
  docentes: { items: [], page: 1, search: '', rol: '', activo: '', pagination: { total: 0, totalPages: 1 } },
  asignaciones: { items: [], page: 1, search: '', activo: '', pagination: { total: 0, totalPages: 1 } },
  alumnos: { items: [], page: 1, search: '', curso: '', paralelo: '', activo: '', pagination: { total: 0, totalPages: 1 } },
  dece: { items: [], page: 1, search: '', activo: '', pagination: { total: 0, totalPages: 1 } },
  editingAlumnoActivo: true,
  editingAlumnoAulaId: null,
  asigSelectedDocente: null,
  asigSelectedAula: null,
  alumnoSelectedAula: null
};

const adminAlert = document.getElementById('adminAlert');
const tabs = document.querySelectorAll('[data-tab]');

// Elementos de Aulas
const aulaForm = document.getElementById('aulaForm');
const aulaFormTitle = document.getElementById('aulaFormTitle');
const aulaEditId = document.getElementById('aulaEditId');
const aulaNombre = document.getElementById('aulaNombre');
const aulaNivel = document.getElementById('aulaNivel');
const aulaCurso = document.getElementById('aulaCurso');
const aulaParalelo = document.getElementById('aulaParalelo');
const aulaPeriodo = document.getElementById('aulaPeriodo');
const aulaCapacidad = document.getElementById('aulaCapacidad');
const btnGuardarAula = document.getElementById('btnGuardarAula');
const btnCancelAula = document.getElementById('btnCancelAula');
const aulasListContainer = document.getElementById('aulasListContainer');
const aulasSearchInput = document.getElementById('aulasSearchInput');
const aulasCursoFilter = document.getElementById('aulasCursoFilter');
const aulasParaleloFilter = document.getElementById('aulasParaleloFilter');
const aulasEstadoFilter = document.getElementById('aulasEstadoFilter');

// Elementos de Docentes
const docenteForm = document.getElementById('docenteForm');
const docenteFormTitle = document.getElementById('docenteFormTitle');
const docenteEditId = document.getElementById('docenteEditId');
const docenteNombres = document.getElementById('docenteNombres');
const docenteApellidos = document.getElementById('docenteApellidos');
const docenteCedula = document.getElementById('docenteCedula');
const docenteTelefono = document.getElementById('docenteTelefono');
const docenteCorreoGroup = document.getElementById('docenteCorreoGroup');
const docenteCorreo = document.getElementById('docenteCorreo');
const docentePasswordGroup = document.getElementById('docentePasswordGroup');
const docentePassword = document.getElementById('docentePassword');
const docenteEspecialidad = document.getElementById('docenteEspecialidad');
const docenteAdminGroup = document.getElementById('docenteAdminGroup');
const docenteEsAdmin = document.getElementById('docenteEsAdmin');
const btnGuardarDocente = document.getElementById('btnGuardarDocente');
const btnCancelDocente = document.getElementById('btnCancelDocente');
const docentesListContainer = document.getElementById('docentesListContainer');
const docentesSearchInput = document.getElementById('docentesSearchInput');
const docentesRolFilter = document.getElementById('docentesRolFilter');
const docentesEstadoFilter = document.getElementById('docentesEstadoFilter');

// Elementos de Asignaciones
const asignacionForm = document.getElementById('asignacionForm');
const asigDocenteId = document.getElementById('asigDocenteId');
const asigDocenteBox = document.getElementById('asigDocenteBox');
const asigDocenteLabel = document.getElementById('asigDocenteLabel');
const asigDocenteSub = document.getElementById('asigDocenteSub');
const btnPickAsigDocente = document.getElementById('btnPickAsigDocente');
const asigAulaId = document.getElementById('asigAulaId');
const asigAulaBox = document.getElementById('asigAulaBox');
const asigAulaLabel = document.getElementById('asigAulaLabel');
const asigAulaSub = document.getElementById('asigAulaSub');
const btnPickAsigAula = document.getElementById('btnPickAsigAula');
const asigTitular = document.getElementById('asigTitular');
const btnGuardarAsignacion = document.getElementById('btnGuardarAsignacion');
const asignacionesListContainer = document.getElementById('asignacionesListContainer');
const asigSearchInput = document.getElementById('asigSearchInput');
const asigEstadoFilter = document.getElementById('asigEstadoFilter');

// Elementos de Alumnos
const alumnoForm = document.getElementById('alumnoForm');
const alumnoFormTitle = document.getElementById('alumnoFormTitle');
const alumnoEditId = document.getElementById('alumnoEditId');
const alumnoNombres = document.getElementById('alumnoNombres');
const alumnoApellidos = document.getElementById('alumnoApellidos');
const alumnoCedula = document.getElementById('alumnoCedula');
const alumnoGenero = document.getElementById('alumnoGenero');
const alumnoCiudad = document.getElementById('alumnoCiudad');
const alumnoNacimiento = document.getElementById('alumnoNacimiento');
const alumnoAvatar = document.getElementById('alumnoAvatar');
const alumnoAulaId = document.getElementById('alumnoAulaId');
const alumnoAulaBox = document.getElementById('alumnoAulaBox');
const alumnoAulaLabel = document.getElementById('alumnoAulaLabel');
const alumnoAulaSub = document.getElementById('alumnoAulaSub');
const btnPickAlumnoAula = document.getElementById('btnPickAlumnoAula');
const btnGuardarAlumno = document.getElementById('btnGuardarAlumno');
const btnCancelAlumno = document.getElementById('btnCancelAlumno');
const alumnosListContainer = document.getElementById('alumnosListContainer');
const alumnosSearchInput = document.getElementById('alumnosSearchInput');
const alumnosCursoFilter = document.getElementById('alumnosCursoFilter');
const alumnosParaleloFilter = document.getElementById('alumnosParaleloFilter');
const alumnosEstadoFilter = document.getElementById('alumnosEstadoFilter');

// Elementos de Personal DECE
const deceForm = document.getElementById('deceForm');
const deceNombres = document.getElementById('deceNombres');
const deceApellidos = document.getElementById('deceApellidos');
const deceCedula = document.getElementById('deceCedula');
const deceTelefono = document.getElementById('deceTelefono');
const deceCorreo = document.getElementById('deceCorreo');
const decePassword = document.getElementById('decePassword');
const deceCargo = document.getElementById('deceCargo');
const btnGuardarDece = document.getElementById('btnGuardarDece');
const deceListContainer = document.getElementById('deceListContainer');
const deceSearchInput = document.getElementById('deceSearchInput');
const deceEstadoFilter = document.getElementById('deceEstadoFilter');

function clearInvalidFields(fields) {
  fields.forEach((field) => {
    if (field) {
      field.classList.remove('is-invalid');
    }
  });
}

function getTodayIsoLocal() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function buildEmptyBox(container, title, text) {
  clearElement(container);
  const box = document.createElement('div');
  box.className = 'empty-state';
  const h3 = document.createElement('h3');
  h3.textContent = title;
  const p = document.createElement('p');
  p.textContent = text;
  box.appendChild(h3);
  box.appendChild(p);
  container.appendChild(box);
}

function createTable(headers) {
  const wrap = document.createElement('div');
  wrap.className = 'table-wrap';
  const table = document.createElement('table');
  table.className = 'data-table';
  const thead = document.createElement('thead');
  const tr = document.createElement('tr');
  headers.forEach((h) => {
    const th = document.createElement('th');
    th.textContent = h;
    tr.appendChild(th);
  });
  thead.appendChild(tr);
  table.appendChild(thead);
  const tbody = document.createElement('tbody');
  table.appendChild(tbody);
  wrap.appendChild(table);
  return { wrap, tbody };
}

function renderPaginationBar(prefix, pagination, itemsCount, onPageChange) {
  const bar = document.getElementById(`${prefix}PaginationBar`);
  const info = document.getElementById(`${prefix}PaginationInfo`);
  const pages = document.getElementById(`${prefix}PaginationPages`);
  clearElement(pages);

  if (!pagination || pagination.total === 0) {
    bar.classList.add('hidden');
    return;
  }

  bar.classList.remove('hidden');
  info.textContent = `Mostrando ${itemsCount} de ${pagination.total} registros · Página ${pagination.page} de ${pagination.totalPages}`;

  if (pagination.totalPages <= 1) {
    return;
  }

  if (pagination.page > 1) {
    const prev = document.createElement('button');
    prev.type = 'button';
    prev.className = 'page-btn';
    prev.textContent = '← Anterior';
    prev.addEventListener('click', () => onPageChange(pagination.page - 1));
    pages.appendChild(prev);
  }

  const start = Math.max(1, pagination.page - 2);
  const end = Math.min(pagination.totalPages, start + 4);
  for (let p = start; p <= end; p += 1) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `page-btn${p === pagination.page ? ' active' : ''}`;
    btn.textContent = String(p);
    btn.addEventListener('click', () => onPageChange(p));
    pages.appendChild(btn);
  }

  if (pagination.page < pagination.totalPages) {
    const next = document.createElement('button');
    next.type = 'button';
    next.className = 'page-btn';
    next.textContent = 'Siguiente →';
    next.addEventListener('click', () => onPageChange(pagination.page + 1));
    pages.appendChild(next);
  }
}

function formatAulaDisplay(aula) {
  if (!aula) {
    return 'Sin matrícula';
  }
  const cursoPart = aula.aula_curso || aula.curso || '';
  const parPart = aula.aula_paralelo || aula.paralelo || '';
  const cod = aula.aula_nombre || aula.nombre || '';
  const cp = cursoPart ? `${cursoPart}${parPart ? ` "${parPart}"` : ''}` : '';
  return cp ? `Aula ${cod} · ${cp}` : `Aula ${cod}`;
}

function populateSelectOptions(selectEl, values, placeholder) {
  const prev = selectEl.value;
  clearElement(selectEl);
  const defOpt = document.createElement('option');
  defOpt.value = '';
  defOpt.textContent = placeholder;
  selectEl.appendChild(defOpt);
  values.forEach((v) => {
    const opt = document.createElement('option');
    opt.value = v;
    opt.textContent = v;
    if (v === prev) {
      opt.selected = true;
    }
    selectEl.appendChild(opt);
  });
}

function renderFilterDropdowns() {
  populateSelectOptions(aulasCursoFilter, state.filtros.cursos, 'Todos los cursos');
  populateSelectOptions(aulasParaleloFilter, state.filtros.paralelos, 'Paralelo');
  populateSelectOptions(alumnosCursoFilter, state.filtros.cursos, 'Todos los cursos');
  populateSelectOptions(alumnosParaleloFilter, state.filtros.paralelos, 'Paralelo');
}

function updateAsigDocenteDisplay(doc) {
  state.asigSelectedDocente = doc || null;
  asigDocenteId.value = doc ? String(doc.id) : '';
  if (doc) {
    asigDocenteLabel.textContent = `${doc.nombres} ${doc.apellidos}`;
    asigDocenteSub.textContent = `C.I. ${doc.cedula || '—'} · ${doc.especialidad || doc.correo}`;
  } else {
    asigDocenteLabel.textContent = 'Selecciona un docente';
    asigDocenteSub.textContent = 'Busca por nombre, cédula o correo';
  }
}

function updateAsigAulaDisplay(aula) {
  state.asigSelectedAula = aula || null;
  asigAulaId.value = aula ? String(aula.id) : '';
  if (aula) {
    asigAulaLabel.textContent = `Aula ${aula.nombre} · ${aula.curso || aula.nivel}${aula.paralelo ? ` "${aula.paralelo}"` : ''}`;
    asigAulaSub.textContent = `${aula.nivel} · ${aula.periodo_lectivo} · ${aula.total_alumnos || 0} est.`;
  } else {
    asigAulaLabel.textContent = 'Selecciona un aula';
    asigAulaSub.textContent = 'Busca por código, curso o paralelo';
  }
}

function updateAlumnoAulaDisplay(aula) {
  state.alumnoSelectedAula = aula || null;
  alumnoAulaId.value = aula ? String(aula.id) : '';
  if (aula) {
    const capText = aula.capacidad ? `${aula.total_alumnos || 0}/${aula.capacidad}` : `${aula.total_alumnos || 0}`;
    alumnoAulaLabel.textContent = `Aula ${aula.nombre} · ${aula.curso || aula.nivel}${aula.paralelo ? ` "${aula.paralelo}"` : ''}`;
    alumnoAulaSub.textContent = `${aula.nivel} · ${aula.periodo_lectivo} · ${capText} est.`;
  } else {
    alumnoAulaLabel.textContent = 'Sin asignar aula todavía';
    alumnoAulaSub.textContent = 'Opcional · Selecciona por código, curso y paralelo';
  }
}

// Sincronizar nivel educativo y curso en formulario de aula
aulaCurso.addEventListener('change', () => {
  if (aulaCurso.value.includes('EGB') || aulaCurso.value.includes('Preparatoria')) {
    aulaNivel.value = 'Educación General Básica';
  } else {
    aulaNivel.value = 'Educación Inicial';
  }
});

aulaNivel.addEventListener('change', () => {
  if (aulaNivel.value === 'Educación General Básica' && !aulaCurso.value.includes('EGB')) {
    aulaCurso.value = '1.º EGB (Preparatoria)';
  } else if (aulaNivel.value === 'Educación Inicial' && aulaCurso.value.includes('EGB')) {
    aulaCurso.value = 'Inicial 1';
  }
});

tabs.forEach((tabBtn) => {
  tabBtn.addEventListener('click', () => {
    tabs.forEach((b) => b.classList.remove('active'));
    tabBtn.classList.add('active');
    hideBanner(adminAlert);
    const selected = tabBtn.dataset.tab;
    ['aulas', 'docentes', 'asignaciones', 'alumnos', 'dece'].forEach((name) => {
      const section = document.getElementById(`tab-${name}`);
      if (section) {
        section.classList.toggle('hidden', name !== selected);
      }
    });
  });
});

// --- RENDER TABLAS ---

function renderAulas() {
  const items = state.aulas.items;
  if (items.length === 0) {
    buildEmptyBox(
      aulasListContainer,
      'Sin aulas para mostrar',
      'No hay aulas que coincidan con los filtros actuales o todavía no hay registros.'
    );
    renderPaginationBar('aulas', state.aulas.pagination, 0, () => {});
    return;
  }

  const { wrap, tbody } = createTable([
    'CÓDIGO',
    'NIVEL Y CURSO',
    'PARALELO',
    'PERIODO',
    'DOCENTE(S)',
    'ALUMNOS',
    'ESTADO',
    'ACCIONES'
  ]);
  items.forEach((aula) => {
    const tr = document.createElement('tr');

    const tdNombre = document.createElement('td');
    tdNombre.style.fontWeight = '800';
    tdNombre.textContent = aula.nombre;

    const tdCurso = document.createElement('td');
    const cMain = document.createElement('div');
    cMain.style.fontWeight = '700';
    cMain.textContent = aula.curso || aula.nivel;
    const cSub = document.createElement('div');
    cSub.className = 'student-meta-sub';
    cSub.textContent = aula.nivel;
    tdCurso.appendChild(cMain);
    tdCurso.appendChild(cSub);

    const tdParalelo = document.createElement('td');
    tdParalelo.style.fontWeight = '700';
    tdParalelo.textContent = aula.paralelo || '—';

    const tdPeriodo = document.createElement('td');
    tdPeriodo.textContent = aula.periodo_lectivo;

    const tdDoc = document.createElement('td');
    tdDoc.style.fontSize = '0.84rem';
    tdDoc.textContent = aula.docentes_asignados || 'Sin asignar';

    const tdAlumnos = document.createElement('td');
    tdAlumnos.style.whiteSpace = 'nowrap';
    tdAlumnos.textContent = aula.capacidad
      ? `${aula.total_alumnos || 0} / ${aula.capacidad}`
      : String(aula.total_alumnos || 0);

    const tdEstado = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = aula.activa ? 'badge badge-mint' : 'badge badge-error';
    badge.textContent = aula.activa ? 'Activa' : 'Inactiva';
    tdEstado.appendChild(badge);

    const tdAcciones = document.createElement('td');
    const actionsWrap = document.createElement('div');
    actionsWrap.className = 'table-actions';

    const editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.className = 'btn btn-lavender btn-sm';
    editBtn.textContent = 'Editar';
    editBtn.addEventListener('click', () => {
      clearInvalidFields([aulaNombre, aulaNivel, aulaCurso, aulaParalelo, aulaPeriodo, aulaCapacidad]);
      aulaEditId.value = String(aula.id);
      aulaFormTitle.textContent = `Editando Aula ${aula.nombre}`;
      aulaNombre.value = aula.nombre;
      aulaNivel.value = aula.nivel;
      if (aula.curso) {
        aulaCurso.value = aula.curso;
      }
      aulaParalelo.value = aula.paralelo || '';
      aulaPeriodo.value = aula.periodo_lectivo;
      aulaCapacidad.value = aula.capacidad || '';
      btnCancelAula.classList.remove('hidden');
      aulaForm.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });

    const toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'btn btn-secondary btn-sm';
    toggleBtn.textContent = aula.activa ? 'Desactivar' : 'Activar';
    toggleBtn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/docente/admin/aulas/${aula.id}/estado`, {
          method: 'PATCH',
          body: JSON.stringify({ activa: !aula.activa })
        });
        await Promise.all([loadAulas(), loadCatalogs()]);
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcciones.appendChild(actionsWrap);

    tr.appendChild(tdNombre);
    tr.appendChild(tdCurso);
    tr.appendChild(tdParalelo);
    tr.appendChild(tdPeriodo);
    tr.appendChild(tdDoc);
    tr.appendChild(tdAlumnos);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcciones);
    tbody.appendChild(tr);
  });

  clearElement(aulasListContainer);
  aulasListContainer.appendChild(wrap);
  renderPaginationBar('aulas', state.aulas.pagination, items.length, (nextPage) => {
    state.aulas.page = nextPage;
    loadAulas();
  });
}

function renderDocentes() {
  const items = state.docentes.items;
  if (items.length === 0) {
    buildEmptyBox(
      docentesListContainer,
      'Sin docentes para mostrar',
      'No hay docentes que coincidan con el criterio de búsqueda o filtro.'
    );
    renderPaginationBar('docentes', state.docentes.pagination, 0, () => {});
    return;
  }

  const { wrap, tbody } = createTable([
    'CÉDULA',
    'DOCENTE',
    'CONTACTO',
    'ROL',
    'AULAS',
    'ESTADO',
    'ACCIONES'
  ]);
  items.forEach((doc) => {
    const tr = document.createElement('tr');

    const tdCed = document.createElement('td');
    tdCed.style.whiteSpace = 'nowrap';
    tdCed.textContent = doc.cedula || '—';

    const tdNombre = document.createElement('td');
    const nMain = document.createElement('div');
    nMain.style.fontWeight = '700';
    nMain.textContent = `${doc.nombres} ${doc.apellidos}`;
    const nSub = document.createElement('div');
    nSub.className = 'student-meta-sub';
    nSub.textContent = doc.especialidad || 'Sin especialidad';
    tdNombre.appendChild(nMain);
    tdNombre.appendChild(nSub);

    const tdContacto = document.createElement('td');
    const cMail = document.createElement('div');
    cMail.textContent = doc.correo;
    const cTel = document.createElement('div');
    cTel.className = 'student-meta-sub';
    cTel.textContent = doc.telefono_contacto || 'Sin teléfono';
    tdContacto.appendChild(cMail);
    tdContacto.appendChild(cTel);

    const tdRol = document.createElement('td');
    const roleBadge = document.createElement('span');
    roleBadge.className = doc.es_administrador ? 'badge badge-lavender' : 'badge badge-mint';
    roleBadge.textContent = doc.es_administrador ? 'Administrador' : 'Docente';
    tdRol.appendChild(roleBadge);

    const tdAulas = document.createElement('td');
    tdAulas.textContent = String(doc.total_aulas || 0);

    const tdEstado = document.createElement('td');
    const stBadge = document.createElement('span');
    const isActive = Boolean(doc.docente_activo && doc.usuario_activo);
    stBadge.className = isActive ? 'badge badge-mint' : 'badge badge-error';
    stBadge.textContent = isActive ? 'Activo' : 'Inactivo';
    tdEstado.appendChild(stBadge);

    const tdAcciones = document.createElement('td');
    const actionsWrap = document.createElement('div');
    actionsWrap.className = 'table-actions';

    const editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.className = 'btn btn-lavender btn-sm';
    editBtn.textContent = 'Editar';
    editBtn.addEventListener('click', () => {
      clearInvalidFields([
        docenteNombres,
        docenteApellidos,
        docenteCedula,
        docenteTelefono,
        docenteCorreo,
        docentePassword,
        docenteEspecialidad
      ]);
      docenteEditId.value = String(doc.id);
      docenteFormTitle.textContent = `Editando ${doc.nombres} ${doc.apellidos}`;
      docenteNombres.value = doc.nombres;
      docenteApellidos.value = doc.apellidos;
      docenteCedula.value = doc.cedula || '';
      docenteTelefono.value = doc.telefono_contacto || '';
      docenteEspecialidad.value = doc.especialidad || '';
      docenteCorreoGroup.classList.add('hidden');
      docentePasswordGroup.classList.add('hidden');
      docenteAdminGroup.classList.add('hidden');
      btnCancelDocente.classList.remove('hidden');
      docenteForm.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });

    const toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'btn btn-secondary btn-sm';
    toggleBtn.textContent = isActive ? 'Desactivar' : 'Activar';
    toggleBtn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/docente/admin/docentes/${doc.id}/estado`, {
          method: 'PATCH',
          body: JSON.stringify({ activo: !isActive })
        });
        await Promise.all([loadDocentes(), loadCatalogs()]);
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcciones.appendChild(actionsWrap);

    tr.appendChild(tdCed);
    tr.appendChild(tdNombre);
    tr.appendChild(tdContacto);
    tr.appendChild(tdRol);
    tr.appendChild(tdAulas);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcciones);
    tbody.appendChild(tr);
  });

  clearElement(docentesListContainer);
  docentesListContainer.appendChild(wrap);
  renderPaginationBar('docentes', state.docentes.pagination, items.length, (nextPage) => {
    state.docentes.page = nextPage;
    loadDocentes();
  });
}

function renderAsignaciones() {
  const items = state.asignaciones.items;
  if (items.length === 0) {
    buildEmptyBox(
      asignacionesListContainer,
      'Sin asignaciones para mostrar',
      'No existen asignaciones con el criterio seleccionado.'
    );
    renderPaginationBar('asig', state.asignaciones.pagination, 0, () => {});
    return;
  }

  const { wrap, tbody } = createTable([
    'DOCENTE',
    'AULA',
    'CURSO / PARALELO',
    'ROL EN AULA',
    'ESTADO',
    'ACCIÓN'
  ]);
  items.forEach((asig) => {
    const tr = document.createElement('tr');

    const tdDoc = document.createElement('td');
    const dMain = document.createElement('div');
    dMain.style.fontWeight = '700';
    dMain.textContent = asig.docente_nombre;
    const dSub = document.createElement('div');
    dSub.className = 'student-meta-sub';
    dSub.textContent = asig.docente_cedula ? `C.I. ${asig.docente_cedula}` : asig.docente_correo;
    tdDoc.appendChild(dMain);
    tdDoc.appendChild(dSub);

    const tdAula = document.createElement('td');
    tdAula.style.fontWeight = '700';
    tdAula.textContent = `Aula ${asig.aula_nombre}`;

    const tdCurso = document.createElement('td');
    tdCurso.textContent = `${asig.aula_curso || asig.aula_nivel}${asig.aula_paralelo ? ` "${asig.aula_paralelo}"` : ''}`;

    const tdRol = document.createElement('td');
    tdRol.textContent = asig.es_titular ? 'Titular' : 'Apoyo';

    const tdEstado = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = asig.activo ? 'badge badge-mint' : 'badge badge-error';
    badge.textContent = asig.activo ? 'Activa' : 'Inactiva';
    tdEstado.appendChild(badge);

    const tdAcc = document.createElement('td');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-secondary btn-sm';
    btn.textContent = asig.activo ? 'Desactivar' : 'Reactivar';
    btn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/docente/admin/asignaciones/${asig.id}/estado`, {
          method: 'PATCH',
          body: JSON.stringify({ activo: !asig.activo })
        });
        await Promise.all([loadAsignaciones(), loadAulas()]);
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });
    tdAcc.appendChild(btn);

    tr.appendChild(tdDoc);
    tr.appendChild(tdAula);
    tr.appendChild(tdCurso);
    tr.appendChild(tdRol);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });

  clearElement(asignacionesListContainer);
  asignacionesListContainer.appendChild(wrap);
  renderPaginationBar('asig', state.asignaciones.pagination, items.length, (nextPage) => {
    state.asignaciones.page = nextPage;
    loadAsignaciones();
  });
}

function renderAlumnos() {
  const items = state.alumnos.items;
  if (items.length === 0) {
    buildEmptyBox(
      alumnosListContainer,
      'Sin alumnos para mostrar',
      'No se encontraron estudiantes con los criterios ingresados.'
    );
    renderPaginationBar('alumnos', state.alumnos.pagination, 0, () => {});
    return;
  }

  const { wrap, tbody } = createTable([
    'CÉDULA',
    'ALUMNO',
    'DETALLE',
    'AULA / CURSO / PARALELO',
    'ESTADO',
    'ACCIONES'
  ]);
  items.forEach((al) => {
    const tr = document.createElement('tr');

    const tdCed = document.createElement('td');
    tdCed.style.whiteSpace = 'nowrap';
    tdCed.textContent = al.cedula || '—';

    const tdNom = document.createElement('td');
    tdNom.style.fontWeight = '700';
    tdNom.textContent = `${al.nombres} ${al.apellidos}`;

    const tdDetalle = document.createElement('td');
    const detTop = document.createElement('div');
    detTop.textContent = `${al.edad} años${al.genero ? ` · ${al.genero}` : ''}`;
    const detSub = document.createElement('div');
    detSub.className = 'student-meta-sub';
    detSub.textContent = al.ciudad || 'Sin ciudad';
    tdDetalle.appendChild(detTop);
    tdDetalle.appendChild(detSub);

    const tdAula = document.createElement('td');
    tdAula.textContent = al.aula_nombre ? formatAulaDisplay(al) : 'Sin matrícula';

    const tdEstado = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = al.activo ? 'badge badge-mint' : 'badge badge-error';
    badge.textContent = al.activo ? 'Activo' : 'Inactivo';
    tdEstado.appendChild(badge);

    const tdAcc = document.createElement('td');
    const actionsWrap = document.createElement('div');
    actionsWrap.className = 'table-actions';

    const editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.className = 'btn btn-lavender btn-sm';
    editBtn.textContent = 'Editar';
    editBtn.addEventListener('click', () => {
      clearInvalidFields([alumnoNombres, alumnoApellidos, alumnoCedula, alumnoNacimiento, alumnoAulaBox]);
      alumnoEditId.value = String(al.id);
      state.editingAlumnoActivo = Boolean(al.activo);
      state.editingAlumnoAulaId = al.aula_id ? Number(al.aula_id) : null;
      alumnoFormTitle.textContent = `Editando ${al.nombres} ${al.apellidos}`;
      alumnoNombres.value = al.nombres;
      alumnoApellidos.value = al.apellidos;
      alumnoCedula.value = al.cedula || '';
      alumnoGenero.value = al.genero || '';
      alumnoCiudad.value = al.ciudad || '';
      alumnoNacimiento.value = String(al.fecha_nacimiento).slice(0, 10);
      alumnoAvatar.value = al.avatar_codigo || 'menta';
      const aulaCatalog = state.activeAulasCatalog.find((a) => Number(a.id) === Number(al.aula_id));
      updateAlumnoAulaDisplay(
        aulaCatalog ||
          (al.aula_id
            ? {
                id: al.aula_id,
                nombre: al.aula_nombre,
                nivel: al.aula_nivel,
                curso: al.aula_curso,
                paralelo: al.aula_paralelo,
                periodo_lectivo: al.periodo_lectivo || ''
              }
            : null)
      );
      btnPickAlumnoAula.disabled = !al.activo;
      btnCancelAlumno.classList.remove('hidden');
      alumnoForm.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });

    const toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'btn btn-secondary btn-sm';
    toggleBtn.textContent = al.activo ? 'Desactivar' : 'Activar';
    toggleBtn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/docente/admin/alumnos/${al.id}/estado`, {
          method: 'PATCH',
          body: JSON.stringify({ activo: !al.activo })
        });
        await Promise.all([loadAlumnos(), loadAulas(), loadCatalogs()]);
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcc.appendChild(actionsWrap);

    tr.appendChild(tdCed);
    tr.appendChild(tdNom);
    tr.appendChild(tdDetalle);
    tr.appendChild(tdAula);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });

  clearElement(alumnosListContainer);
  alumnosListContainer.appendChild(wrap);
  renderPaginationBar('alumnos', state.alumnos.pagination, items.length, (nextPage) => {
    state.alumnos.page = nextPage;
    loadAlumnos();
  });
}

function renderPersonalDece() {
  const items = state.dece.items;
  if (items.length === 0) {
    buildEmptyBox(
      deceListContainer,
      'Sin personal DECE para mostrar',
      'No hay integrantes del equipo DECE con los filtros actuales.'
    );
    renderPaginationBar('dece', state.dece.pagination, 0, () => {});
    return;
  }

  const { wrap, tbody } = createTable(['CÉDULA', 'NOMBRE', 'CONTACTO', 'CARGO', 'ESTADO', 'ACCIÓN']);
  items.forEach((p) => {
    const tr = document.createElement('tr');
    const isActive = Boolean(p.dece_activo && p.usuario_activo);

    const tdCed = document.createElement('td');
    tdCed.style.whiteSpace = 'nowrap';
    tdCed.textContent = p.cedula || '—';

    const tdNom = document.createElement('td');
    tdNom.style.fontWeight = '700';
    tdNom.textContent = `${p.nombres} ${p.apellidos}`;

    const tdCon = document.createElement('td');
    const mEl = document.createElement('div');
    mEl.textContent = p.correo;
    const tEl = document.createElement('div');
    tEl.className = 'student-meta-sub';
    tEl.textContent = p.telefono_contacto || 'Sin teléfono';
    tdCon.appendChild(mEl);
    tdCon.appendChild(tEl);

    const tdCargo = document.createElement('td');
    tdCargo.textContent = p.cargo;

    const tdEst = document.createElement('td');
    const badge = document.createElement('span');
    badge.className = isActive ? 'badge badge-mint' : 'badge badge-error';
    badge.textContent = isActive ? 'Activo' : 'Inactivo';
    tdEst.appendChild(badge);

    const tdAcc = document.createElement('td');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-secondary btn-sm';
    btn.textContent = isActive ? 'Desactivar' : 'Activar';
    btn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/docente/admin/dece/${p.id}/estado`, {
          method: 'PATCH',
          body: JSON.stringify({ activo: !isActive })
        });
        await loadPersonalDece();
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });
    tdAcc.appendChild(btn);

    tr.appendChild(tdCed);
    tr.appendChild(tdNom);
    tr.appendChild(tdCon);
    tr.appendChild(tdCargo);
    tr.appendChild(tdEst);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });

  clearElement(deceListContainer);
  deceListContainer.appendChild(wrap);
  renderPaginationBar('dece', state.dece.pagination, items.length, (nextPage) => {
    state.dece.page = nextPage;
    loadPersonalDece();
  });
}

// --- RESETS Y VALIDACIONES ---

function resetAulaForm() {
  aulaEditId.value = '';
  aulaFormTitle.textContent = 'Registrar nueva aula';
  aulaForm.reset();
  aulaNivel.value = 'Educación Inicial';
  aulaCurso.value = 'Inicial 1';
  aulaPeriodo.value = '2026-2027';
  clearInvalidFields([aulaNombre, aulaNivel, aulaCurso, aulaParalelo, aulaPeriodo, aulaCapacidad]);
  btnCancelAula.classList.add('hidden');
}

function resetDocenteForm() {
  docenteEditId.value = '';
  docenteFormTitle.textContent = 'Registrar docente';
  docenteForm.reset();
  clearInvalidFields([
    docenteNombres,
    docenteApellidos,
    docenteCedula,
    docenteTelefono,
    docenteCorreo,
    docentePassword,
    docenteEspecialidad
  ]);
  docenteCorreoGroup.classList.remove('hidden');
  docentePasswordGroup.classList.remove('hidden');
  docenteAdminGroup.classList.remove('hidden');
  btnCancelDocente.classList.add('hidden');
}

function resetAlumnoForm() {
  alumnoEditId.value = '';
  state.editingAlumnoActivo = true;
  state.editingAlumnoAulaId = null;
  alumnoFormTitle.textContent = 'Registrar alumno';
  alumnoForm.reset();
  updateAlumnoAulaDisplay(null);
  btnPickAlumnoAula.disabled = false;
  clearInvalidFields([
    alumnoNombres,
    alumnoApellidos,
    alumnoCedula,
    alumnoNacimiento,
    alumnoAulaBox
  ]);
  btnCancelAlumno.classList.add('hidden');
}

btnCancelAula.addEventListener('click', resetAulaForm);
btnCancelDocente.addEventListener('click', resetDocenteForm);
btnCancelAlumno.addEventListener('click', resetAlumnoForm);

function validateAulaForm() {
  clearInvalidFields([aulaNombre, aulaNivel, aulaCurso, aulaParalelo, aulaPeriodo, aulaCapacidad]);
  const nombre = aulaNombre.value.trim();
  const nivel = aulaNivel.value.trim();
  const curso = aulaCurso.value.trim();
  const paralelo = aulaParalelo.value.trim().toUpperCase();
  const periodoLectivo = aulaPeriodo.value.trim();
  const capRaw = aulaCapacidad.value.trim();

  if (!AULA_CODE_REGEX.test(nombre)) {
    aulaNombre.classList.add('is-invalid');
    return 'El código de aula debe ser numérico (por ejemplo 305, 201, 402 o 103).';
  }
  if (nivel.length < 2 || nivel.length > 50) {
    aulaNivel.classList.add('is-invalid');
    return 'Selecciona un nivel educativo válido.';
  }
  if (curso.length < 2 || curso.length > 60) {
    aulaCurso.classList.add('is-invalid');
    return 'Selecciona el curso o grado del aula.';
  }
  if (!paralelo || paralelo.length > 10) {
    aulaParalelo.classList.add('is-invalid');
    return 'Ingresa el paralelo del aula (ej. A, B, C).';
  }
  if (periodoLectivo.length < 2 || periodoLectivo.length > 30) {
    aulaPeriodo.classList.add('is-invalid');
    return 'El periodo lectivo debe tener entre 2 y 30 caracteres.';
  }
  if (capRaw) {
    const cap = Number(capRaw);
    if (!Number.isInteger(cap) || cap < 1 || cap > 500) {
      aulaCapacidad.classList.add('is-invalid');
      return 'La capacidad debe ser un número entero entre 1 y 500.';
    }
  }
  return null;
}

function validateDocenteForm(isEdit) {
  clearInvalidFields([
    docenteNombres,
    docenteApellidos,
    docenteCedula,
    docenteTelefono,
    docenteCorreo,
    docentePassword,
    docenteEspecialidad
  ]);
  const nombres = docenteNombres.value.trim();
  const apellidos = docenteApellidos.value.trim();
  const cedula = docenteCedula.value.trim();
  const especialidad = docenteEspecialidad.value.trim();

  if (nombres.length < 2 || nombres.length > 100) {
    docenteNombres.classList.add('is-invalid');
    return 'Los nombres deben tener entre 2 y 100 caracteres.';
  }
  if (apellidos.length < 2 || apellidos.length > 100) {
    docenteApellidos.classList.add('is-invalid');
    return 'Los apellidos deben tener entre 2 y 100 caracteres.';
  }
  if (cedula && !isValidEcCedula(cedula)) {
    docenteCedula.classList.add('is-invalid');
    return 'La cédula del docente debe tener 10 dígitos ecuatorianos válidos.';
  }
  if (especialidad.length > 100) {
    docenteEspecialidad.classList.add('is-invalid');
    return 'La especialidad no debe superar los 100 caracteres.';
  }
  if (!isEdit) {
    const correo = docenteCorreo.value.trim().toLowerCase();
    const password = docentePassword.value;
    if (!correo || correo.length > 150 || !EMAIL_REGEX.test(correo)) {
      docenteCorreo.classList.add('is-invalid');
      return 'Ingresa un correo electrónico válido (máximo 150 caracteres).';
    }
    if (password.length < 8 || password.length > 72) {
      docentePassword.classList.add('is-invalid');
      return 'La contraseña inicial debe tener entre 8 y 72 caracteres.';
    }
  }
  return null;
}

function validateAlumnoForm() {
  clearInvalidFields([alumnoNombres, alumnoApellidos, alumnoCedula, alumnoNacimiento, alumnoAulaBox]);
  const nombres = alumnoNombres.value.trim();
  const apellidos = alumnoApellidos.value.trim();
  const cedula = alumnoCedula.value.trim();
  const fechaNacimiento = alumnoNacimiento.value;

  if (nombres.length < 2 || nombres.length > 100) {
    alumnoNombres.classList.add('is-invalid');
    return 'Los nombres del alumno deben tener entre 2 y 100 caracteres.';
  }
  if (apellidos.length < 2 || apellidos.length > 100) {
    alumnoApellidos.classList.add('is-invalid');
    return 'Los apellidos del alumno deben tener entre 2 y 100 caracteres.';
  }
  if (cedula && !isValidEcCedula(cedula)) {
    alumnoCedula.classList.add('is-invalid');
    return 'La cédula del alumno debe tener 10 dígitos ecuatorianos válidos.';
  }
  if (!fechaNacimiento || fechaNacimiento < '1900-01-01' || fechaNacimiento > getTodayIsoLocal()) {
    alumnoNacimiento.classList.add('is-invalid');
    return 'Ingresa una fecha de nacimiento válida que no sea futura.';
  }
  return null;
}

// --- SELECTORES MODALES ---

btnPickAsigDocente.addEventListener('click', () => {
  openSelectorModal({
    title: 'Seleccionar docente activo',
    searchPlaceholder: 'Buscar por nombres, apellidos, cédula, correo o especialidad...',
    fetchItems: async ({ search, page }) => {
      const p = new URLSearchParams({ activo: 'true', page: String(page), pageSize: '10' });
      if (search.trim()) {
        p.set('search', search.trim());
      }
      const res = await apiRequest(`/api/docente/admin/docentes?${p.toString()}`);
      return { items: res.data.docentes || [], pagination: res.data.pagination };
    },
    renderItem: (doc) => ({
      id: doc.id,
      title: `${doc.nombres} ${doc.apellidos}`,
      subtitle: `C.I. ${doc.cedula || '—'} · ${doc.correo} · ${doc.especialidad || 'Sin especialidad'}`,
      badge: doc.es_administrador ? 'Admin' : 'Docente',
      badgeClass: doc.es_administrador ? 'badge badge-lavender' : 'badge badge-mint'
    }),
    selectedId: asigDocenteId.value || null,
    selectedItem: state.asigSelectedDocente,
    onConfirm: (doc) => {
      if (doc) {
        asigDocenteBox.classList.remove('is-invalid');
        updateAsigDocenteDisplay(doc);
      }
    }
  });
});

function openAulaPickerModal({ selectedId, selectedItem, allowEmpty, onConfirm }) {
  openSelectorModal({
    title: 'Seleccionar aula activa',
    searchPlaceholder: 'Buscar por código numérico, curso, paralelo o docente...',
    filters: [
      {
        key: 'curso',
        label: 'Filtrar por curso',
        options: [
          { value: '', label: 'Todos los cursos' },
          ...state.filtros.cursos.map((c) => ({ value: c, label: c }))
        ]
      },
      {
        key: 'paralelo',
        label: 'Paralelo',
        options: [
          { value: '', label: 'Todos paralelos' },
          ...state.filtros.paralelos.map((p) => ({ value: p, label: `Paralelo ${p}` }))
        ]
      }
    ],
    fetchItems: async ({ search, filters, page }) => {
      const p = new URLSearchParams({ activa: 'true', page: String(page), pageSize: '10' });
      if (search.trim()) {
        p.set('search', search.trim());
      }
      if (filters.curso) {
        p.set('curso', filters.curso);
      }
      if (filters.paralelo) {
        p.set('paralelo', filters.paralelo);
      }
      const res = await apiRequest(`/api/docente/admin/aulas?${p.toString()}`);
      return { items: res.data.aulas || [], pagination: res.data.pagination };
    },
    renderItem: (aula) => {
      const cap = aula.capacidad ? `${aula.total_alumnos || 0}/${aula.capacidad}` : `${aula.total_alumnos || 0}`;
      return {
        id: aula.id,
        title: `Aula ${aula.nombre} · ${aula.curso || aula.nivel}${aula.paralelo ? ` "${aula.paralelo}"` : ''}`,
        subtitle: `${aula.nivel} · ${aula.periodo_lectivo} · Docente: ${aula.docentes_asignados || 'Sin asignar'}`,
        badge: `${cap} est.`,
        badgeClass: 'badge badge-mint'
      };
    },
    selectedId,
    selectedItem,
    allowEmpty,
    emptyLabel: 'Sin asignar aula',
    onConfirm
  });
}

btnPickAsigAula.addEventListener('click', () => {
  openAulaPickerModal({
    selectedId: asigAulaId.value || null,
    selectedItem: state.asigSelectedAula,
    allowEmpty: false,
    onConfirm: (aula) => {
      if (aula) {
        asigAulaBox.classList.remove('is-invalid');
        updateAsigAulaDisplay(aula);
      }
    }
  });
});

btnPickAlumnoAula.addEventListener('click', () => {
  openAulaPickerModal({
    selectedId: alumnoAulaId.value || null,
    selectedItem: state.alumnoSelectedAula,
    allowEmpty: true,
    onConfirm: (aula) => {
      alumnoAulaBox.classList.remove('is-invalid');
      updateAlumnoAulaDisplay(aula);
    }
  });
});

// --- SUBMITS DE FORMULARIOS ---

aulaForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);

  const errorMsg = validateAulaForm();
  if (errorMsg) {
    showBanner(adminAlert, 'error', errorMsg);
    return;
  }

  const id = aulaEditId.value;
  const payload = {
    nombre: aulaNombre.value.trim(),
    nivel: aulaNivel.value.trim(),
    curso: aulaCurso.value.trim(),
    paralelo: aulaParalelo.value.trim().toUpperCase(),
    periodoLectivo: aulaPeriodo.value.trim(),
    capacidad: aulaCapacidad.value.trim() ? Number(aulaCapacidad.value.trim()) : null
  };

  btnGuardarAula.disabled = true;
  try {
    if (id) {
      await apiRequest(`/api/docente/admin/aulas/${id}`, {
        method: 'PUT',
        body: JSON.stringify(payload)
      });
      showBanner(adminAlert, 'success', 'Aula actualizada correctamente.');
    } else {
      await apiRequest('/api/docente/admin/aulas', {
        method: 'POST',
        body: JSON.stringify(payload)
      });
      showBanner(adminAlert, 'success', 'Aula registrada correctamente.');
    }
    resetAulaForm();
    await Promise.all([loadAulas(), loadCatalogs()]);
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarAula.disabled = false;
  }
});

docenteForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);

  const id = docenteEditId.value;
  const errorMsg = validateDocenteForm(Boolean(id));
  if (errorMsg) {
    showBanner(adminAlert, 'error', errorMsg);
    return;
  }

  btnGuardarDocente.disabled = true;
  try {
    if (id) {
      await apiRequest(`/api/docente/admin/docentes/${id}`, {
        method: 'PUT',
        body: JSON.stringify({
          nombres: docenteNombres.value.trim(),
          apellidos: docenteApellidos.value.trim(),
          cedula: docenteCedula.value.trim() || null,
          telefonoContacto: docenteTelefono.value.trim(),
          especialidad: docenteEspecialidad.value.trim()
        })
      });
      showBanner(adminAlert, 'success', 'Docente actualizado correctamente.');
    } else {
      await apiRequest('/api/docente/admin/docentes', {
        method: 'POST',
        body: JSON.stringify({
          nombres: docenteNombres.value.trim(),
          apellidos: docenteApellidos.value.trim(),
          cedula: docenteCedula.value.trim() || null,
          telefonoContacto: docenteTelefono.value.trim(),
          correo: docenteCorreo.value.trim(),
          password: docentePassword.value,
          especialidad: docenteEspecialidad.value.trim(),
          esAdministrador: docenteEsAdmin.checked
        })
      });
      showBanner(adminAlert, 'success', 'Docente creado correctamente.');
    }
    resetDocenteForm();
    await Promise.all([loadDocentes(), loadCatalogs()]);
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarDocente.disabled = false;
  }
});

asignacionForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);
  clearInvalidFields([asigDocenteBox, asigAulaBox]);

  const docenteId = Number(asigDocenteId.value);
  const aulaId = Number(asigAulaId.value);

  if (!docenteId || !aulaId) {
    if (!docenteId) {
      asigDocenteBox.classList.add('is-invalid');
    }
    if (!aulaId) {
      asigAulaBox.classList.add('is-invalid');
    }
    showBanner(adminAlert, 'error', 'Selecciona un docente activo y un aula activa para asignar.');
    return;
  }

  btnGuardarAsignacion.disabled = true;
  try {
    await apiRequest('/api/docente/admin/asignaciones', {
      method: 'POST',
      body: JSON.stringify({
        docenteId,
        aulaId,
        esTitular: asigTitular.checked
      })
    });
    showBanner(adminAlert, 'success', 'Docente asignado al aula correctamente.');
    await Promise.all([loadAsignaciones(), loadAulas(), loadDocentes()]);
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarAsignacion.disabled = false;
  }
});

alumnoForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);

  const errorMsg = validateAlumnoForm();
  if (errorMsg) {
    showBanner(adminAlert, 'error', errorMsg);
    return;
  }

  const id = alumnoEditId.value;
  const payload = {
    nombres: alumnoNombres.value.trim(),
    apellidos: alumnoApellidos.value.trim(),
    cedula: alumnoCedula.value.trim() || null,
    genero: alumnoGenero.value || null,
    ciudad: alumnoCiudad.value.trim() || null,
    fechaNacimiento: alumnoNacimiento.value,
    avatarCodigo: alumnoAvatar.value,
    aulaId: alumnoAulaId.value ? Number(alumnoAulaId.value) : null
  };

  btnGuardarAlumno.disabled = true;
  try {
    if (id) {
      await apiRequest(`/api/docente/admin/alumnos/${id}`, {
        method: 'PUT',
        body: JSON.stringify(payload)
      });
      if (state.editingAlumnoActivo && payload.aulaId !== state.editingAlumnoAulaId) {
        await apiRequest(`/api/docente/admin/alumnos/${id}/matricula`, {
          method: 'PUT',
          body: JSON.stringify({ aulaId: payload.aulaId })
        });
      }
      showBanner(adminAlert, 'success', 'Alumno actualizado correctamente.');
    } else {
      await apiRequest('/api/docente/admin/alumnos', {
        method: 'POST',
        body: JSON.stringify(payload)
      });
      showBanner(adminAlert, 'success', 'Alumno registrado correctamente.');
    }
    resetAlumnoForm();
    await Promise.all([loadAlumnos(), loadAulas(), loadCatalogs()]);
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarAlumno.disabled = false;
  }
});

deceForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);
  clearInvalidFields([deceNombres, deceApellidos, deceCedula, deceCorreo, decePassword]);

  const nombres = deceNombres.value.trim();
  const apellidos = deceApellidos.value.trim();
  const cedula = deceCedula.value.trim();
  const correo = deceCorreo.value.trim().toLowerCase();
  const password = decePassword.value;

  if (nombres.length < 2 || apellidos.length < 2) {
    showBanner(adminAlert, 'error', 'Ingresa nombres y apellidos válidos para el personal DECE.');
    return;
  }
  if (cedula && !isValidEcCedula(cedula)) {
    deceCedula.classList.add('is-invalid');
    showBanner(adminAlert, 'error', 'La cédula ingresada no es válida.');
    return;
  }
  if (!EMAIL_REGEX.test(correo)) {
    deceCorreo.classList.add('is-invalid');
    showBanner(adminAlert, 'error', 'Ingresa un correo electrónico válido.');
    return;
  }
  if (password.length < 8 || password.length > 72) {
    decePassword.classList.add('is-invalid');
    showBanner(adminAlert, 'error', 'La contraseña inicial debe tener entre 8 y 72 caracteres.');
    return;
  }

  btnGuardarDece.disabled = true;
  try {
    await apiRequest('/api/docente/admin/dece', {
      method: 'POST',
      body: JSON.stringify({
        nombres,
        apellidos,
        cedula: cedula || null,
        telefonoContacto: deceTelefono.value.trim(),
        correo,
        password,
        cargo: deceCargo.value.trim() || 'Orientación y Bienestar'
      })
    });
    deceForm.reset();
    deceCargo.value = 'Orientación y Bienestar';
    showBanner(adminAlert, 'success', 'Personal DECE registrado correctamente.');
    await loadPersonalDece();
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarDece.disabled = false;
  }
});

// --- CARGAS PAGINADAS DESDE POSTGRESQL ---

async function loadCatalogs() {
  const [filtrosRes, aulasRes, docsRes] = await Promise.all([
    apiRequest('/api/docente/admin/filtros'),
    apiRequest('/api/docente/admin/aulas?activa=true&page=1&pageSize=100'),
    apiRequest('/api/docente/admin/docentes?activo=true&page=1&pageSize=100')
  ]);
  state.filtros = filtrosRes.data || { niveles: [], cursos: [], paralelos: [], periodos: [] };
  state.activeAulasCatalog = aulasRes.data.aulas || [];
  state.activeDocentesCatalog = docsRes.data.docentes || [];
  renderFilterDropdowns();

  if (!asigDocenteId.value && state.activeDocentesCatalog.length > 0) {
    updateAsigDocenteDisplay(state.activeDocentesCatalog[0]);
  }
  if (!asigAulaId.value && state.activeAulasCatalog.length > 0) {
    updateAsigAulaDisplay(state.activeAulasCatalog[0]);
  }
}

async function loadAulas() {
  const p = new URLSearchParams({
    page: String(state.aulas.page),
    pageSize: '10'
  });
  if (state.aulas.search) {
    p.set('search', state.aulas.search);
  }
  if (state.aulas.curso) {
    p.set('curso', state.aulas.curso);
  }
  if (state.aulas.paralelo) {
    p.set('paralelo', state.aulas.paralelo);
  }
  if (state.aulas.activa) {
    p.set('activa', state.aulas.activa);
  }
  const res = await apiRequest(`/api/docente/admin/aulas?${p.toString()}`);
  state.aulas.items = res.data.aulas || [];
  state.aulas.pagination = res.data.pagination || { total: 0, page: 1, totalPages: 1 };
  renderAulas();
}

async function loadDocentes() {
  const p = new URLSearchParams({
    page: String(state.docentes.page),
    pageSize: '10'
  });
  if (state.docentes.search) {
    p.set('search', state.docentes.search);
  }
  if (state.docentes.rol) {
    p.set('rol', state.docentes.rol);
  }
  if (state.docentes.activo) {
    p.set('activo', state.docentes.activo);
  }
  const res = await apiRequest(`/api/docente/admin/docentes?${p.toString()}`);
  state.docentes.items = res.data.docentes || [];
  state.docentes.pagination = res.data.pagination || { total: 0, page: 1, totalPages: 1 };
  renderDocentes();
}

async function loadAsignaciones() {
  const p = new URLSearchParams({
    page: String(state.asignaciones.page),
    pageSize: '10'
  });
  if (state.asignaciones.search) {
    p.set('search', state.asignaciones.search);
  }
  if (state.asignaciones.activo) {
    p.set('activo', state.asignaciones.activo);
  }
  const res = await apiRequest(`/api/docente/admin/asignaciones?${p.toString()}`);
  state.asignaciones.items = res.data.asignaciones || [];
  state.asignaciones.pagination = res.data.pagination || { total: 0, page: 1, totalPages: 1 };
  renderAsignaciones();
}

async function loadAlumnos() {
  const p = new URLSearchParams({
    page: String(state.alumnos.page),
    pageSize: '12'
  });
  if (state.alumnos.search) {
    p.set('search', state.alumnos.search);
  }
  if (state.alumnos.curso) {
    p.set('curso', state.alumnos.curso);
  }
  if (state.alumnos.paralelo) {
    p.set('paralelo', state.alumnos.paralelo);
  }
  if (state.alumnos.activo) {
    p.set('activo', state.alumnos.activo);
  }
  const res = await apiRequest(`/api/docente/admin/alumnos?${p.toString()}`);
  state.alumnos.items = res.data.alumnos || [];
  state.alumnos.pagination = res.data.pagination || { total: 0, page: 1, totalPages: 1 };
  renderAlumnos();
}

async function loadPersonalDece() {
  const p = new URLSearchParams({
    page: String(state.dece.page),
    pageSize: '10'
  });
  if (state.dece.search) {
    p.set('search', state.dece.search);
  }
  if (state.dece.activo) {
    p.set('activo', state.dece.activo);
  }
  const res = await apiRequest(`/api/docente/admin/dece?${p.toString()}`);
  state.dece.items = res.data.personalDece || [];
  state.dece.pagination = res.data.pagination || { total: 0, page: 1, totalPages: 1 };
  renderPersonalDece();
}

function bindDebouncedSearch(inputEl, onSearch) {
  let timer = null;
  inputEl.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      onSearch(inputEl.value.trim());
    }, 250);
  });
}

bindDebouncedSearch(aulasSearchInput, (val) => {
  state.aulas.search = val;
  state.aulas.page = 1;
  loadAulas();
});
[aulasCursoFilter, aulasParaleloFilter, aulasEstadoFilter].forEach((sel) => {
  sel.addEventListener('change', () => {
    state.aulas.curso = aulasCursoFilter.value;
    state.aulas.paralelo = aulasParaleloFilter.value;
    state.aulas.activa = aulasEstadoFilter.value;
    state.aulas.page = 1;
    loadAulas();
  });
});

bindDebouncedSearch(docentesSearchInput, (val) => {
  state.docentes.search = val;
  state.docentes.page = 1;
  loadDocentes();
});
[docentesRolFilter, docentesEstadoFilter].forEach((sel) => {
  sel.addEventListener('change', () => {
    state.docentes.rol = docentesRolFilter.value;
    state.docentes.activo = docentesEstadoFilter.value;
    state.docentes.page = 1;
    loadDocentes();
  });
});

bindDebouncedSearch(asigSearchInput, (val) => {
  state.asignaciones.search = val;
  state.asignaciones.page = 1;
  loadAsignaciones();
});
asigEstadoFilter.addEventListener('change', () => {
  state.asignaciones.activo = asigEstadoFilter.value;
  state.asignaciones.page = 1;
  loadAsignaciones();
});

bindDebouncedSearch(alumnosSearchInput, (val) => {
  state.alumnos.search = val;
  state.alumnos.page = 1;
  loadAlumnos();
});
[alumnosCursoFilter, alumnosParaleloFilter, alumnosEstadoFilter].forEach((sel) => {
  sel.addEventListener('change', () => {
    state.alumnos.curso = alumnosCursoFilter.value;
    state.alumnos.paralelo = alumnosParaleloFilter.value;
    state.alumnos.activo = alumnosEstadoFilter.value;
    state.alumnos.page = 1;
    loadAlumnos();
  });
});

bindDebouncedSearch(deceSearchInput, (val) => {
  state.dece.search = val;
  state.dece.page = 1;
  loadPersonalDece();
});
deceEstadoFilter.addEventListener('change', () => {
  state.dece.activo = deceEstadoFilter.value;
  state.dece.page = 1;
  loadPersonalDece();
});

(async () => {
  const user = await requireDocenteSession({ requireAdmin: true });
  if (!user) {
    return;
  }
  try {
    await loadCatalogs();
    await Promise.all([
      loadAulas(),
      loadDocentes(),
      loadAsignaciones(),
      loadAlumnos(),
      loadPersonalDece()
    ]);
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  }
})();
