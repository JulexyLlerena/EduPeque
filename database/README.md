# Base de datos EduPeque (PostgreSQL 17)

Esta carpeta almacena los scripts SQL oficiales del proyecto en PostgreSQL:

- Esquema relacional base (`schema.sql`): tipos enumerados, 22 tablas, claves foráneas, restricciones, índices, funciones PL/pgSQL y triggers de actualización automática.
- Datos semilla de catálogos del sistema (`seed.sql`): roles, categorías de conducta y catálogo de juegos sin datos personales.
- Migración versionada (`migrations/001_fortalecimiento_pg.sql`): índices únicos parciales (`uq_matriculas_alumno_activa`, `uq_seguimientos_dece_alumno_activo`), checks, funciones (`fn_calcular_edad_alumno`, `fn_expirar_codigos_vencidos`, `fn_consolidado_dece_por_aula` con cursor explícito), triggers adicionales (`trg_observacion_dece_auto_acompanamiento`, `trg_progreso_actividad_completado`) y procedimientos almacenados transaccionales (`sp_matricular_alumno_seguro`, `sp_registrar_conducta_y_derivacion`, `sp_vincular_representante_por_codigo`).
- Migración versionada (`migrations/002_catalogos_y_funciones_modulo.sql`): catálogos estáticos idempotentes (`insignias` y `actividades_educativas` para misiones y hábitos en casa, sincronizados también en `seed.sql`), función `fn_evaluar_insignias_alumno(BIGINT)` y triggers automáticos `trg_progreso_desbloquea_insignias` y `trg_juego_desbloquea_insignias`.

## Inicialización desde cero

```bash
cd backend
npm run db:setup
psql -v ON_ERROR_STOP=1 -h localhost -p 5432 -U postgres -d edupeque -f ../database/migrations/001_fortalecimiento_pg.sql
psql -v ON_ERROR_STOP=1 -h localhost -p 5432 -U postgres -d edupeque -f ../database/migrations/002_catalogos_y_funciones_modulo.sql
```

Luego, para crear el administrador inicial desde Python:

```powershell
cd backend_py
.\.venv\Scripts\python.exe -m app.scripts.init_admin
```
