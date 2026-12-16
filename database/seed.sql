-- EduPeque | Datos semilla exclusivos de catálogos del sistema (PostgreSQL)
-- IMPORTANTE: Este archivo NO contiene datos personales ni registros operativos ficticios.

-- Catálogo de los tres perfiles definidos en el prototipo
INSERT INTO roles (codigo, nombre, descripcion)
VALUES
  ('DOCENTE', 'Docente', 'Personal docente encargado de aulas, alumnos y registros de conducta'),
  ('REPRESENTANTE', 'Representante', 'Madre, padre o representante legal vinculado a sus hijos'),
  ('DECE', 'Equipo DECE', 'Personal del Departamento de Consejería Estudiantil')
ON CONFLICT (codigo) DO UPDATE SET
  nombre = EXCLUDED.nombre,
  descripcion = EXCLUDED.descripcion;

-- Catálogo de categorías de conducta del prototipo
INSERT INTO categorias_conducta (nombre, descripcion, activa)
VALUES
  ('Convivencia', 'Interacción respetuosa, trabajo en equipo, espera de turnos y cuidado mutuo', TRUE),
  ('Autonomía', 'Iniciativa personal, organización de materiales y hábitos cotidianos', TRUE),
  ('Emociones', 'Reconocimiento, expresión saludable y regulación emocional', TRUE)
ON CONFLICT (nombre) DO UPDATE SET
  descripcion = EXCLUDED.descripcion,
  activa = EXCLUDED.activa;

-- Catálogo estático del juego de memoria del prototipo
INSERT INTO juegos (codigo, nombre, habilidad, total_parejas, activo)
VALUES
  ('BOSQUE_PAREJAS', 'El bosque de las parejas', 'Memoria y atención', 3, TRUE)
ON CONFLICT (codigo) DO UPDATE SET
  nombre = EXCLUDED.nombre,
  habilidad = EXCLUDED.habilidad,
  total_parejas = EXCLUDED.total_parejas,
  activo = EXCLUDED.activo;
