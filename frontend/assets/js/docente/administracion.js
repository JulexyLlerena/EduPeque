import { apiRequest } from '../api.js';
import { requireDocenteSession } from '../auth-guard.js';
import { clearElement, showBanner, hideBanner } from '../ui.js';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

const state = {
  aulas: [],
  docentes: [],
  asignaciones: [],
  alumnos: [],
  editingAlumnoActivo: true,
  editingAlumnoAulaId: null
};

const adminAlert = document.getElementById('adminAlert');
const tabs = document.querySelectorAll('[data-tab]');

// Elementos de Aulas
const aulaForm = document.getElementById('aulaForm');
const aulaFormTitle = document.getElementById('aulaFormTitle');
const aulaEditId = document.getElementById('aulaEditId');
const aulaNombre = document.getElementById('aulaNombre');
const aulaNivel = document.getElementById('aulaNivel');
const aulaPeriodo = document.getElementById('aulaPeriodo');
const aulaCapacidad = document.getElementById('aulaCapacidad');
const btnGuardarAula = document.getElementById('btnGuardarAula');
const btnCancelAula = document.getElementById('btnCancelAula');
const aulasListContainer = document.getElementById('aulasListContainer');

// Elementos de Docentes
const docenteForm = document.getElementById('docenteForm');
const docenteFormTitle = document.getElementById('docenteFormTitle');
const docenteEditId = document.getElementById('docenteEditId');
const docenteNombres = document.getElementById('docenteNombres');
const docenteApellidos = document.getElementById('docenteApellidos');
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

// Elementos de Asignaciones
const asignacionForm = document.getElementById('asignacionForm');
const asigDocenteSelect = document.getElementById('asigDocenteSelect');
const asigAulaSelect = document.getElementById('asigAulaSelect');
const asigTitular = document.getElementById('asigTitular');
const btnGuardarAsignacion = document.getElementById('btnGuardarAsignacion');
const asignacionesListContainer = document.getElementById('asignacionesListContainer');

// Elementos de Alumnos
const alumnoForm = document.getElementById('alumnoForm');
const alumnoFormTitle = document.getElementById('alumnoFormTitle');
const alumnoEditId = document.getElementById('alumnoEditId');
const alumnoNombres = document.getElementById('alumnoNombres');
const alumnoApellidos = document.getElementById('alumnoApellidos');
const alumnoNacimiento = document.getElementById('alumnoNacimiento');
const alumnoAvatar = document.getElementById('alumnoAvatar');
const alumnoAulaSelect = document.getElementById('alumnoAulaSelect');
const btnGuardarAlumno = document.getElementById('btnGuardarAlumno');
const btnCancelAlumno = document.getElementById('btnCancelAlumno');
const alumnosListContainer = document.getElementById('alumnosListContainer');

function clearInvalidFields(fields) {
  fields.forEach((field) => field.classList.remove('is-invalid'));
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

tabs.forEach((tabBtn) => {
  tabBtn.addEventListener('click', () => {
    tabs.forEach((b) => b.classList.remove('active'));
    tabBtn.classList.add('active');
    hideBanner(adminAlert);
    const selected = tabBtn.dataset.tab;
    ['aulas', 'docentes', 'asignaciones', 'alumnos'].forEach((name) => {
      const section = document.getElementById(`tab-${name}`);
      if (name === selected) {
        section.classList.remove('hidden');
      } else {
        section.classList.add('hidden');
      }
    });
  });
});

function renderAulas() {
  if (state.aulas.length === 0) {
    buildEmptyBox(aulasListContainer, 'Todavía no hay aulas registradas', 'Crea la primera aula desde el formulario.');
    return;
  }

  const { wrap, tbody } = createTable(['AULA', 'NIVEL / PERIODO', 'ALUMNOS', 'ESTADO', 'ACCIONES']);
  state.aulas.forEach((aula) => {
    const tr = document.createElement('tr');

    const tdNombre = document.createElement('td');
    tdNombre.style.fontWeight = '700';
    tdNombre.textContent = aula.nombre;

    const tdNivel = document.createElement('td');
    tdNivel.textContent = `${aula.nivel} · ${aula.periodo_lectivo}`;

    const tdAlumnos = document.createElement('td');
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
      clearInvalidFields([aulaNombre, aulaNivel, aulaPeriodo, aulaCapacidad]);
      aulaEditId.value = String(aula.id);
      aulaFormTitle.textContent = `Editando ${aula.nombre}`;
      aulaNombre.value = aula.nombre;
      aulaNivel.value = aula.nivel;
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
        await loadAll();
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcciones.appendChild(actionsWrap);

    tr.appendChild(tdNombre);
    tr.appendChild(tdNivel);
    tr.appendChild(tdAlumnos);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcciones);
    tbody.appendChild(tr);
  });

  clearElement(aulasListContainer);
  aulasListContainer.appendChild(wrap);
}

function renderDocentes() {
  if (state.docentes.length === 0) {
    buildEmptyBox(docentesListContainer, 'Sin docentes registrados', 'Registra docentes desde el formulario.');
    return;
  }

  const { wrap, tbody } = createTable(['DOCENTE', 'CORREO', 'ROL', 'ESTADO', 'ACCIONES']);
  state.docentes.forEach((doc) => {
    const tr = document.createElement('tr');

    const tdNombre = document.createElement('td');
    tdNombre.style.fontWeight = '700';
    tdNombre.textContent = `${doc.nombres} ${doc.apellidos}`;

    const tdCorreo = document.createElement('td');
    tdCorreo.textContent = doc.correo;

    const tdRol = document.createElement('td');
    const roleBadge = document.createElement('span');
    roleBadge.className = doc.es_administrador ? 'badge badge-lavender' : 'badge badge-mint';
    roleBadge.textContent = doc.es_administrador ? 'Administrador' : 'Docente';
    tdRol.appendChild(roleBadge);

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
        docenteCorreo,
        docentePassword,
        docenteEspecialidad
      ]);
      docenteEditId.value = String(doc.id);
      docenteFormTitle.textContent = `Editando ${doc.nombres} ${doc.apellidos}`;
      docenteNombres.value = doc.nombres;
      docenteApellidos.value = doc.apellidos;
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
        await loadAll();
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcciones.appendChild(actionsWrap);

    tr.appendChild(tdNombre);
    tr.appendChild(tdCorreo);
    tr.appendChild(tdRol);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcciones);
    tbody.appendChild(tr);
  });

  clearElement(docentesListContainer);
  docentesListContainer.appendChild(wrap);
}

function renderAsignaciones() {
  clearElement(asigDocenteSelect);
  clearElement(asigAulaSelect);

  const activeDocentes = state.docentes.filter((d) => d.docente_activo && d.usuario_activo);
  const activeAulas = state.aulas.filter((a) => a.activa);

  if (activeDocentes.length === 0) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = '-- No hay docentes activos --';
    asigDocenteSelect.appendChild(opt);
  } else {
    activeDocentes.forEach((d) => {
      const opt = document.createElement('option');
      opt.value = String(d.id);
      opt.textContent = `${d.nombres} ${d.apellidos}`;
      asigDocenteSelect.appendChild(opt);
    });
  }

  if (activeAulas.length === 0) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = '-- No hay aulas activas --';
    asigAulaSelect.appendChild(opt);
  } else {
    activeAulas.forEach((a) => {
      const opt = document.createElement('option');
      opt.value = String(a.id);
      opt.textContent = `${a.nombre} (${a.nivel})`;
      asigAulaSelect.appendChild(opt);
    });
  }

  if (btnGuardarAsignacion) {
    btnGuardarAsignacion.disabled = activeDocentes.length === 0 || activeAulas.length === 0;
  }

  if (state.asignaciones.length === 0) {
    buildEmptyBox(asignacionesListContainer, 'Todavía no hay asignaciones', 'Asigna un docente a un aula activa.');
    return;
  }

  const { wrap, tbody } = createTable(['DOCENTE', 'AULA', 'ESTADO', 'ACCIÓN']);
  state.asignaciones.forEach((asig) => {
    const tr = document.createElement('tr');
    const tdDoc = document.createElement('td');
    tdDoc.textContent = asig.docente_nombre;
    const tdAula = document.createElement('td');
    tdAula.textContent = `${asig.aula_nombre} (${asig.aula_nivel})`;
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
        await loadAll();
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });
    tdAcc.appendChild(btn);

    tr.appendChild(tdDoc);
    tr.appendChild(tdAula);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });

  clearElement(asignacionesListContainer);
  asignacionesListContainer.appendChild(wrap);
}

function renderAlumnos() {
  clearElement(alumnoAulaSelect);
  const emptyOpt = document.createElement('option');
  emptyOpt.value = '';
  emptyOpt.textContent = '-- Sin asignar aula todavía --';
  alumnoAulaSelect.appendChild(emptyOpt);

  state.aulas
    .filter((a) => a.activa)
    .forEach((a) => {
      const opt = document.createElement('option');
      opt.value = String(a.id);
      opt.textContent = `${a.nombre} (${a.nivel})`;
      alumnoAulaSelect.appendChild(opt);
    });

  if (state.alumnos.length === 0) {
    buildEmptyBox(alumnosListContainer, 'Todavía no hay alumnos registrados', 'Registra alumnos desde el formulario.');
    return;
  }

  const { wrap, tbody } = createTable(['ALUMNO', 'EDAD', 'AULA MATRÍCULA', 'ESTADO', 'ACCIONES']);
  state.alumnos.forEach((al) => {
    const tr = document.createElement('tr');
    const tdNom = document.createElement('td');
    tdNom.style.fontWeight = '700';
    tdNom.textContent = `${al.nombres} ${al.apellidos}`;

    const tdEdad = document.createElement('td');
    tdEdad.style.whiteSpace = 'nowrap';
    tdEdad.textContent = `${al.edad} años`;

    const tdAula = document.createElement('td');
    tdAula.textContent = al.aula_nombre ? `${al.aula_nombre} (${al.aula_nivel})` : 'Sin matrícula';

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
      clearInvalidFields([alumnoNombres, alumnoApellidos, alumnoNacimiento, alumnoAulaSelect]);
      alumnoEditId.value = String(al.id);
      state.editingAlumnoActivo = Boolean(al.activo);
      state.editingAlumnoAulaId = al.aula_id ? Number(al.aula_id) : null;
      alumnoFormTitle.textContent = `Editando ${al.nombres} ${al.apellidos}`;
      alumnoNombres.value = al.nombres;
      alumnoApellidos.value = al.apellidos;
      alumnoNacimiento.value = String(al.fecha_nacimiento).slice(0, 10);
      alumnoAvatar.value = al.avatar_codigo || 'menta';
      alumnoAulaSelect.value = al.aula_id ? String(al.aula_id) : '';
      alumnoAulaSelect.disabled = !al.activo;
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
        await loadAll();
      } catch (error) {
        showBanner(adminAlert, 'error', error.message);
      }
    });

    actionsWrap.appendChild(editBtn);
    actionsWrap.appendChild(toggleBtn);
    tdAcc.appendChild(actionsWrap);

    tr.appendChild(tdNom);
    tr.appendChild(tdEdad);
    tr.appendChild(tdAula);
    tr.appendChild(tdEstado);
    tr.appendChild(tdAcc);
    tbody.appendChild(tr);
  });

  clearElement(alumnosListContainer);
  alumnosListContainer.appendChild(wrap);
}

function resetAulaForm() {
  aulaEditId.value = '';
  aulaFormTitle.textContent = 'Registrar nueva aula';
  aulaForm.reset();
  clearInvalidFields([aulaNombre, aulaNivel, aulaPeriodo, aulaCapacidad]);
  btnCancelAula.classList.add('hidden');
}

function resetDocenteForm() {
  docenteEditId.value = '';
  docenteFormTitle.textContent = 'Registrar docente';
  docenteForm.reset();
  clearInvalidFields([docenteNombres, docenteApellidos, docenteCorreo, docentePassword, docenteEspecialidad]);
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
  alumnoAulaSelect.disabled = false;
  clearInvalidFields([alumnoNombres, alumnoApellidos, alumnoNacimiento, alumnoAulaSelect]);
  btnCancelAlumno.classList.add('hidden');
}

btnCancelAula.addEventListener('click', resetAulaForm);
btnCancelDocente.addEventListener('click', resetDocenteForm);
btnCancelAlumno.addEventListener('click', resetAlumnoForm);

function validateAulaForm() {
  clearInvalidFields([aulaNombre, aulaNivel, aulaPeriodo, aulaCapacidad]);
  const nombre = aulaNombre.value.trim();
  const nivel = aulaNivel.value.trim();
  const periodoLectivo = aulaPeriodo.value.trim();
  const capRaw = aulaCapacidad.value.trim();

  if (nombre.length < 2 || nombre.length > 80) {
    aulaNombre.classList.add('is-invalid');
    return 'El nombre del aula debe tener entre 2 y 80 caracteres.';
  }
  if (nivel.length < 2 || nivel.length > 50) {
    aulaNivel.classList.add('is-invalid');
    return 'El nivel del aula debe tener entre 2 y 50 caracteres.';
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
  clearInvalidFields([docenteNombres, docenteApellidos, docenteCorreo, docentePassword, docenteEspecialidad]);
  const nombres = docenteNombres.value.trim();
  const apellidos = docenteApellidos.value.trim();
  const especialidad = docenteEspecialidad.value.trim();

  if (nombres.length < 2 || nombres.length > 100) {
    docenteNombres.classList.add('is-invalid');
    return 'Los nombres deben tener entre 2 y 100 caracteres.';
  }
  if (apellidos.length < 2 || apellidos.length > 100) {
    docenteApellidos.classList.add('is-invalid');
    return 'Los apellidos deben tener entre 2 y 100 caracteres.';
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
  clearInvalidFields([alumnoNombres, alumnoApellidos, alumnoNacimiento, alumnoAulaSelect]);
  const nombres = alumnoNombres.value.trim();
  const apellidos = alumnoApellidos.value.trim();
  const fechaNacimiento = alumnoNacimiento.value;

  if (nombres.length < 2 || nombres.length > 100) {
    alumnoNombres.classList.add('is-invalid');
    return 'Los nombres del alumno deben tener entre 2 y 100 caracteres.';
  }
  if (apellidos.length < 2 || apellidos.length > 100) {
    alumnoApellidos.classList.add('is-invalid');
    return 'Los apellidos del alumno deben tener entre 2 y 100 caracteres.';
  }
  if (!fechaNacimiento || fechaNacimiento < '1900-01-01' || fechaNacimiento > getTodayIsoLocal()) {
    alumnoNacimiento.classList.add('is-invalid');
    return 'Ingresa una fecha de nacimiento válida que no sea futura.';
  }
  return null;
}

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
    await loadAll();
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
          correo: docenteCorreo.value.trim(),
          password: docentePassword.value,
          especialidad: docenteEspecialidad.value.trim(),
          esAdministrador: docenteEsAdmin.checked
        })
      });
      showBanner(adminAlert, 'success', 'Docente creado correctamente.');
    }
    resetDocenteForm();
    await loadAll();
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarDocente.disabled = false;
  }
});

asignacionForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideBanner(adminAlert);
  clearInvalidFields([asigDocenteSelect, asigAulaSelect]);

  const docenteId = Number(asigDocenteSelect.value);
  const aulaId = Number(asigAulaSelect.value);

  if (!docenteId || !aulaId) {
    if (!docenteId) {
      asigDocenteSelect.classList.add('is-invalid');
    }
    if (!aulaId) {
      asigAulaSelect.classList.add('is-invalid');
    }
    showBanner(adminAlert, 'error', 'Debes contar con un docente activo y un aula activa para asignar.');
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
    await loadAll();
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
    fechaNacimiento: alumnoNacimiento.value,
    avatarCodigo: alumnoAvatar.value,
    aulaId: alumnoAulaSelect.value ? Number(alumnoAulaSelect.value) : null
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
    await loadAll();
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  } finally {
    btnGuardarAlumno.disabled = false;
  }
});

async function loadAll() {
  const [aulasRes, docentesRes, asigRes, alumnosRes] = await Promise.all([
    apiRequest('/api/docente/admin/aulas'),
    apiRequest('/api/docente/admin/docentes'),
    apiRequest('/api/docente/admin/asignaciones'),
    apiRequest('/api/docente/admin/alumnos')
  ]);

  state.aulas = aulasRes.data.aulas || [];
  state.docentes = docentesRes.data.docentes || [];
  state.asignaciones = asigRes.data.asignaciones || [];
  state.alumnos = alumnosRes.data.alumnos || [];

  renderAulas();
  renderDocentes();
  renderAsignaciones();
  renderAlumnos();
}

(async () => {
  const user = await requireDocenteSession({ requireAdmin: true });
  if (!user) {
    return;
  }
  try {
    await loadAll();
  } catch (error) {
    showBanner(adminAlert, 'error', error.message);
  }
})();
