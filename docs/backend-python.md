# Guía del Backend Python (FastAPI + PostgreSQL 17) — EduPeque

Esta guía documenta la configuración, arquitectura, endpoints, seguridad, base de datos y pruebas del backend en **Python + FastAPI** ubicado en `backend_py/`.

---

## 1. Requisitos e instalación

1. **Python 3.12+** (verificado en **Python 3.15.3** sobre Windows).
2. **PostgreSQL 17** activo y base `edupeque` inicializada con `database/schema.sql`, `database/seed.sql`, `database/migrations/001_fortalecimiento_pg.sql` y `database/migrations/002_catalogos_y_funciones_modulo.sql`.

### Creación del entorno virtual e instalación de dependencias

```powershell
cd backend_py
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

En Linux/macOS:

```bash
cd backend_py
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

---

## 2. Variables de entorno (`.env`)

El backend Python reutiliza el archivo `.env` ubicado en la **raíz del repositorio** (nunca subir `.env` ni `.venv` a Git).

Para configurarlo en un equipo nuevo:

```powershell
Copy-Item .env.example .env
```

Completa en `.env` los valores reales locales sin publicarlos:

- `PORT=3000`
- `NODE_ENV=development`
- `DB_HOST=localhost`
- `DB_PORT=5432`
- `DB_NAME=edupeque`
- `DB_USER=edupeque_app`
- `DB_PASSWORD=<tu_contraseña_local>`
- `SESSION_SECRET=<secreto_aleatorio_de_al_menos_32_caracteres>`
- `SESSION_MAX_AGE_MS=28800000`
- `CLIENT_ORIGIN=http://localhost:3000`

---

## 3. Ejecución y scripts de utilidad

### Verificar conexión y objetos PostgreSQL

```powershell
cd backend_py
.\.venv\Scripts\python.exe -m app.scripts.verify_db
```

### Crear docente administrador inicial (solo en instalaciones nuevas)

```powershell
cd backend_py
.\.venv\Scripts\python.exe -m app.scripts.init_admin
```

### Iniciar el servidor FastAPI (Uvicorn)

```powershell
cd backend_py
.\.venv\Scripts\python.exe -m app.server
```

> Nota Windows: `app.server` inicia Uvicorn usando `asyncio.SelectorEventLoop`, necesario para compatibilidad con `psycopg_pool.AsyncConnectionPool`.

La API y el frontend estático quedan disponibles en `http://localhost:3000`.
En entorno `development`, la especificación OpenAPI se expone en `/api/docs`.

---

## 4. Arquitectura en capas (`backend_py/app/`)

- **`core/config.py`**: lectura tipada y validación de arranque desde `.env` mediante `pydantic-settings`.
- **`core/database.py`**: pool asíncrono `psycopg_pool.AsyncConnectionPool` (`dict_row`) y manejador `transaction()`.
- **`core/exceptions.py`**: `AppError` y mapeo centralizado de `RequestValidationError` (HTTP `400`) y SQLSTATE PostgreSQL (`23505 -> 409`, `23503 -> 400`, `22001/23502/22P02/23514 -> 400`, `EP404 -> 404`, `EP409 -> 409`) al formato JSON uniforme `{ ok, message, details? }`.
- **`core/security.py`**: verificación `bcrypt` en tiempo constante (evita enumeración temporal de correos), cookies `HttpOnly` (`edupeque.sid`) firmadas con HMAC-SHA256 sobre `SESSION_SECRET`, compatibilidad de tabla `sessions` con `connect-pg-simple`, cabeceras HTTP de seguridad (CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`) y protección CSRF por validación estricta de `Origin`/`Referer` en métodos mutables.
- **`core/rate_limit.py`**: limitación por ventana deslizante en `/api/auth/login` y validación de códigos de invitación.
- **`api/deps.py`**: dependencias FastAPI (`get_current_user`, `require_role`, `require_docente_admin`) con verificación activa de perfil (`docentes`, `personal_dece`, `representantes`).
- **`schemas/`**: contratos Pydantic v2 estrictos (`StrictBool`, rangos, longitudes y alias compatibles con el frontend).
- **`services/`**: lógica de negocio, transiciones DECE, control de acceso por aula o vinculación familiar.
- **`repositories/`**: consultas SQL parametrizadas con Psycopg 3 e invocaciones a funciones/procedimientos PostgreSQL.

---

## 5. Catálogo de Endpoints

### General y Autenticación
- `GET /api/health`: estado del servicio y conectividad PostgreSQL.
- `POST /api/auth/login`: autenticación por rol (`DOCENTE`, `DECE`, `REPRESENTANTE`) con regeneración de sesión.
- `POST /api/auth/logout`: revocación de sesión en PostgreSQL y limpieza de cookie.
- `GET /api/auth/me`: usuario autenticado actual.

### Módulo Docente (`/api/docente`, rol `DOCENTE`)
- `GET /api/docente/panel`: aulas asignadas, KPIs diarios y listado paginado/filtrado de alumnos.
- `GET /api/docente/categorias`: categorías activas de conducta.
- `GET /api/docente/alumnos`: alumnos disponibles por aula.
- `GET /api/docente/alumnos/{alumnoId}/historial`: historial conductual paginado con filtros de fecha/categoría.
- `POST /api/docente/conducta`: registro de conducta + derivación atómica DECE (`sp_registrar_conducta_y_derivacion`).
- `GET /api/docente/codigos`: listado de códigos de vinculación del alcance del docente.
- `POST /api/docente/codigos`: generación CSPRNG de código de 8 caracteres.
- `PATCH /api/docente/codigos/{codigoId}/revocar`: revocación de código activo.
- `GET /api/docente/codigos/validar/{codigo}`: validación con verificación de alcance de aula y rate limiting.
- `GET /api/docente/reportes?aulaId={id}`: métricas agregadas por aula (`porAula`) y por categoría (`porCategoria`) dentro del alcance del docente o administrador.

### Administración Docente (`/api/docente/admin`, rol `DOCENTE` + `esAdministrador`)
- `GET/POST /api/docente/admin/docentes`, `PUT /api/docente/admin/docentes/{docenteId}`, `PATCH /api/docente/admin/docentes/{docenteId}/estado`
- `GET/POST /api/docente/admin/aulas`, `PUT /api/docente/admin/aulas/{aulaId}`, `PATCH /api/docente/admin/aulas/{aulaId}/estado`
- `GET/POST /api/docente/admin/asignaciones`, `PATCH /api/docente/admin/asignaciones/{asignacionId}/estado`
- `GET/POST /api/docente/admin/alumnos`, `PUT /api/docente/admin/alumnos/{alumnoId}`, `PATCH /api/docente/admin/alumnos/{alumnoId}/estado`, `PUT /api/docente/admin/alumnos/{alumnoId}/matricula` (usa `sp_matricular_alumno_seguro`)
- `GET /api/docente/admin/dece`, `POST /api/docente/admin/dece` (`nombres`, `apellidos`, `correo`, `password`, `cargo`), `PATCH /api/docente/admin/dece/{personalDeceId}/estado` (`{ "activo": boolean }`): gestión de cuentas del equipo DECE.

### Módulo DECE (`/api/dece`, rol `DECE`)
- `GET /api/dece/panel`: KPIs, aulas activas y casos ordenados por prioridad.
- `GET /api/dece/casos/{seguimientoId}`: detalle del caso y bitácora confidencial.
- `GET /api/dece/casos/{seguimientoId}/historial`: historial conductual paginado y KPIs del alumno asociado al seguimiento (`fechaInicio`, `fechaFin`, `categoriaId`, `page`).
- `PATCH /api/dece/casos/{seguimientoId}/estado`: cambio de estado con máquina de transiciones (`CERRADO` solo reabre a `EN_ACOMPANAMIENTO`).
- `POST /api/dece/casos/{seguimientoId}/observaciones`: registro de nota interna (avanza `PENDIENTE_REVISION -> EN_ACOMPANAMIENTO` vía trigger).
- `GET /api/dece/reportes`: consolidado por aula vía cursor `fn_consolidado_dece_por_aula`.

### Módulos Familiar e Infantil (`/api/familia`, `/api/infantil`)
- **Onboarding público de primer representante** (sin sesión previa, sujeto a rate limiting):
  - `GET /api/familia/registro/validar/{codigo}`: verifica si un código de 8 caracteres está vigente y devuelve `alumnoNombre` y `fechaExpiracion`.
  - `POST /api/familia/registro` (crea atómicamente `usuarios` con rol `REPRESENTANTE`, `representantes`, canjea el código vía `sp_vincular_representante_por_codigo` y emite cookie de sesión `edupeque.sid`). Ejemplo de cuerpo:
    ```json
    {
      "codigo": "A1B2C3D4",
      "nombres": "Andrea",
      "apellidos": "Luna",
      "correo": "andrea@ejemplo.com",
      "password": "MiPasswordSeguro1",
      "telefonoContacto": "0998887766",
      "parentesco": "Madre"
    }
    ```
- **Endpoints autenticados (rol `REPRESENTANTE`, verifican vinculación activa en `vinculaciones_familiares`)**:
  - `GET /api/familia/codigos/validar/{codigo}` y `POST /api/familia/vincular` (`sp_vincular_representante_por_codigo` para vincular hijos adicionales).
  - `GET /api/familia/categorias`: categorías activas de conducta para filtros del historial familiar.
  - `GET /api/familia/hijos`, `GET /api/familia/hijos/{alumnoId}/resumen?mes=YYYY-MM` (incluye `docente_nombre`, `kpis`, `fortaleza`, `mesesDisponibles`, `avancesRecientes`, `ultimaBuenaNoticia`, `habitosCasa`), `GET /api/familia/hijos/{alumnoId}/historial` (aislamiento total respecto a `observaciones_dece` y `requiere_seguimiento_dece`).
  - `GET /api/familia/hijos/{alumnoId}/reporte?formato=json|csv`: descarga de reporte familiar en JSON o CSV UTF-8 sin datos internos DECE.
  - `GET /api/infantil/alumnos/{alumnoId}/aventura`, `PATCH /api/infantil/alumnos/{alumnoId}/avatar`, `POST /api/infantil/alumnos/{alumnoId}/misiones/{actividadId}/iniciar`, `POST /api/infantil/alumnos/{alumnoId}/misiones/{actividadId}/completar`, `GET /api/infantil/alumnos/{alumnoId}/juegos/resultados`, `POST /api/infantil/alumnos/{alumnoId}/juegos/resultados` (con desbloqueo automático de insignias vía triggers).

> Nota sobre peticiones mutables (`POST`, `PUT`, `PATCH`, `DELETE`): toda llamada desde navegador autenticado debe incluir `credentials: 'include'` en `fetch` (ya configurado en `frontend/assets/js/api.js`) para enviar la cookie `HttpOnly` `edupeque.sid` y pasar la validación CSRF por `Origin`/`Referer` contra `CLIENT_ORIGIN`.

---

## 6. Objetos PostgreSQL 17 (`database/migrations/001` y `002`)

Para aplicar las migraciones aditivas en orden sobre una base inicializada:

```powershell
psql -v ON_ERROR_STOP=1 -h localhost -p 5432 -U postgres -d edupeque -f database/migrations/001_fortalecimiento_pg.sql
psql -v ON_ERROR_STOP=1 -h localhost -p 5432 -U postgres -d edupeque -f database/migrations/002_catalogos_y_funciones_modulo.sql
```

Objetos incorporados en `001_fortalecimiento_pg.sql`:
- **Índices únicos parciales:** `uq_matriculas_alumno_activa`, `uq_seguimientos_dece_alumno_activo`, e índice parcial `idx_codigos_activos_expiracion`.
- **Restricciones CHECK:** `chk_codigos_expiracion_valida`, `chk_resultados_juegos_estrellas`.
- **Funciones (FN):** `fn_calcular_edad_alumno(DATE)`, `fn_expirar_codigos_vencidos()`, y `fn_consolidado_dece_por_aula(VARCHAR)` (con cursor explícito `cur_aulas`).
- **Triggers:** `trg_observacion_dece_auto_acompanamiento` (avanza `PENDIENTE_REVISION -> EN_ACOMPANAMIENTO`) y `trg_progreso_actividad_completado` (sella `fecha_completado`), además de los triggers existentes de `updated_at` y `fecha_actualizacion`.
- **Procedimientos almacenados (SP):** `sp_matricular_alumno_seguro` (bloqueo `FOR UPDATE` contra sobrecupo concurrente), `sp_registrar_conducta_y_derivacion` (atomicidad conducta + caso DECE) y `sp_vincular_representante_por_codigo` (canje atómico de código OTP).

Objetos y catálogos incorporados en `002_catalogos_y_funciones_modulo.sql` (y sincronizados en `database/seed.sql`):
- **Catálogos estáticos idempotentes:** 3 insignias (`GRAN_COMPANERO`, `CORAZON_AMABLE`, `EXPLORADOR_BOSQUE`), 3 misiones infantiles (`MISION_INFANTIL`) y 2 hábitos para casa (`HABITO_CASA`).
- **Función y triggers de insignias:** `fn_evaluar_insignias_alumno(BIGINT)`, `fn_trg_evaluar_insignias()` y los triggers `trg_progreso_desbloquea_insignias` (en `progreso_actividades_alumno`) y `trg_juego_desbloquea_insignias` (en `resultados_juegos`), que otorgan insignias automáticamente de forma independiente del cliente.

---

## 7. Pruebas automatizadas y calidad de código

El directorio `backend_py/tests/` cubre pruebas unitarias, integración real con PostgreSQL 17, concurrencia, seguridad y regresión de contratos del frontend:

- `tests/test_core_foundation.py`: configuración `.env`, `/api/health`, archivos estáticos y manejo uniforme de errores.
- `tests/test_unit_and_express_compat.py`: validadores, Pydantic estricto, compatibilidad de firma de cookies con `express-session`/`cookie-signature`, rate limiting, límite de cuerpo JSON (`256 KB`) y máquina de estados DECE con mocks.
- `tests/test_auth_and_security.py`: login/logout/`/api/auth/me`, protección contra enumeración temporal, bloqueo de perfiles inactivos, CSRF (`Origin`) y fuerza bruta (`429`).
- `tests/test_docente_and_admin.py`: ciclo completo Docente y Administración Docente, bloqueo IDOR entre aulas y control de capacidad vía `sp_matricular_alumno_seguro`.
- `tests/test_dece_and_reports.py`: panel DECE, transiciones de estado, trigger automático al registrar observación y reportes consolidados por cursor (`fn_consolidado_dece_por_aula`).
- `tests/test_familia_and_infantil.py`: validación/canje de códigos, aislamiento de `observaciones_dece` y endpoints infantiles (avatar, misiones, juegos).
- `tests/test_postgres_objects_unit.py`: verificación directa de `fn_calcular_edad_alumno`, `fn_expirar_codigos_vencidos`, triggers y restricciones `CHECK`/`UNIQUE`.
- `tests/test_security_and_concurrency.py`: payloads SQLi, validaciones estrictas y concurrencia real (matrícula al límite, derivación DECE simultánea y canje simultáneo de código único).
- `tests/test_frontend_contract_regression.py`: verificación de las 14 páginas HTML y de los campos JSON esperados por los scripts de `frontend/assets/js/`.
- `tests/test_module_integration_complete.py`: integración completa de los nuevos endpoints (`GET /api/docente/reportes`, `GET/POST/PATCH /api/docente/admin/dece`, `GET /api/dece/casos/{id}/historial`, `GET /api/familia/registro/validar/{codigo}`, `POST /api/familia/registro`, `GET /api/familia/categorias`, `GET /api/familia/hijos/{id}/resumen?mes=...`, `GET /api/familia/hijos/{id}/reporte?formato=json|csv`, `POST /api/infantil/alumnos/{id}/misiones/{id}/iniciar`, `/completar` con triggers de insignias y `GET/POST /api/infantil/alumnos/{id}/juegos/resultados`).

```powershell
cd backend_py
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check app tests
```

---

## 8. Evaluación de reemplazo de Node.js y compatibilidad de sesiones

- **Compatibilidad de sesiones Express ↔ FastAPI:** Ambos backends persisten sesiones en la tabla `sessions` (`sid`, `sess JSON`, `expire TIMESTAMPTZ(6)`), firman la cookie `edupeque.sid` con el mismo formato `s:<sid>.<HMAC-SHA256-Base64-sin-padding>` sobre `SESSION_SECRET` y verifican contraseñas con hashes `bcrypt` compatibles (`$2b$12$...`).
- **Paridad funcional y mejoras:** `backend_py/` conserva el 100 % de las rutas activas de `backend/` (`/api/health`, `/api/auth/*`, `/api/docente/*`, `/api/docente/admin/*`), incorpora el montaje completo de `/api/dece/*`, agrega `/api/familia/*` y `/api/infantil/*`, corrige enumeración temporal en login, agrega validación CSRF por `Origin`/`Referer`, límite de payload JSON de `256 KB` y respalda las operaciones concurrentes con índices únicos parciales y procedimientos almacenados en PostgreSQL 17.
- **Criterio de transición:** `backend/` (Node.js) permanece intacto como respaldo operativo mientras el equipo realiza pruebas manuales de aceptación en el navegador sobre `backend_py/` (`http://localhost:3000`). Solo tras completar dicha aceptación en entorno local/staging se recomienda retirar el arranque Node.js.

---

## 9. Pendiente exclusivo del Frontend para el equipo

Toda la lógica de servidor, seguridad, validaciones y persistencia en PostgreSQL ya está resuelta y probada en `backend_py/`. Para completar visualmente la aplicación en el frontend sin reescribir lógica de negocio, al equipo le corresponde únicamente conectar o añadir las vistas en `frontend/`:

1. **Módulo Docente y Administración (`frontend/pages/docente/`):**
   - `mi-aula.html`, `registrar-conducta.html`, `historial-alumnos.html`, `codigos-vinculacion.html` y `administracion.html` ya están conectados a la API.
   - Agregar en `administracion.html` + `assets/js/docente/administracion.js` la pestaña/tabla de gestión de personal DECE consumiendo `GET /api/docente/admin/dece`, `POST /api/docente/admin/dece` y `PATCH /api/docente/admin/dece/{personalDeceId}/estado`.
   - Agregar vista o modal de reportes docentes en `frontend/pages/docente/` consumiendo `GET /api/docente/reportes`.

2. **Módulo DECE (`frontend/pages/dece/seguimiento.html` y `assets/js/dece/seguimiento.js`):**
   - `seguimiento.js` ya soporta sesión DECE (`/api/auth/me` y botón salir `/api/auth/logout`) manteniendo el respaldo visual de prototipo si no hay sesión iniciada.
   - Completar la conexión de las tarjetas/listado, detalle y bitácora de `seguimiento.html` con `GET /api/dece/panel`, `GET /api/dece/casos/{seguimientoId}`, `GET /api/dece/casos/{seguimientoId}/historial`, `PATCH /api/dece/casos/{seguimientoId}/estado`, `POST /api/dece/casos/{seguimientoId}/observaciones` y `GET /api/dece/reportes`.

3. **Módulo Familiar (`frontend/pages/familia/`):**
   - Conectar `vinculacion.html` (`assets/js/familia/vinculacion.js`) con `GET /api/familia/registro/validar/{codigo}` y `POST /api/familia/registro` (para representantes nuevos) o `GET /api/familia/codigos/validar/{codigo}` y `POST /api/familia/vincular` (cuando ya exista sesión `REPRESENTANTE`).
   - Crear y enlazar `<script type="module">` para `resumen.html` (consumiendo `GET /api/familia/hijos` y `GET /api/familia/hijos/{alumnoId}/resumen?mes=...`, además de `authGuard` para sesión `REPRESENTANTE`).
   - Crear y enlazar `<script type="module">` para `historial.html` (consumiendo `GET /api/familia/categorias`, `GET /api/familia/hijos/{alumnoId}/historial` y el botón de descarga hacia `GET /api/familia/hijos/{alumnoId}/reporte?formato=csv`).

4. **Módulo Infantil (`frontend/pages/familia/`):**
   - Conectar `mi-aventura.html` (`assets/js/familia/mi-aventura.js`) con `GET /api/infantil/alumnos/{alumnoId}/aventura`, `POST /api/infantil/alumnos/{alumnoId}/misiones/{actividadId}/iniciar` y `/completar`.
   - Conectar `mi-avatar.html` (`assets/js/familia/mi-avatar.js`) con `PATCH /api/infantil/alumnos/{alumnoId}/avatar`.
   - Conectar `juego-memoria.html` (`assets/js/familia/juego-memoria.js`) con `POST /api/infantil/alumnos/{alumnoId}/juegos/resultados`, y agregar un script en `juego-resultados.html` para mostrar `GET /api/infantil/alumnos/{alumnoId}/juegos/resultados`.

> Nota para el equipo: al editar o añadir scripts en `frontend/assets/js/`, ejecutar `cd backend && npm run lint` y `node backend/tests/verify-links.js` desde la raíz para conservar el estándar ESLint (`eqeqeq`, `curly`, `no-var`, `prefer-const`, `no-alert`) y la compatibilidad de rutas de GitHub Pages.

---

## 10. Flujo Git del equipo

```bash
git checkout backend-python
git status
git log --oneline -n 10
```

Antes de compartir cambios, verificar siempre que `.env` y `backend_py/.venv/` estén ignorados (`git check-ignore -v .env backend_py/.venv`).
