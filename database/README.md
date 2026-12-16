# Base de datos EduPeque (PostgreSQL)

Esta carpeta almacena los scripts SQL oficiales del proyecto en PostgreSQL:

- Esquema relacional (`schema.sql`): tipos enumerados, tablas, claves foráneas, restricciones, índices, funciones PL/pgSQL y triggers de actualización automática.
- Datos semilla de catálogos del sistema (`seed.sql`): roles, categorías de conducta y catálogo de juegos sin datos personales.

Para inicializar la base de datos y el usuario de aplicación desde cero:

```bash
cd backend
npm run db:setup
npm run db:init-admin
```
