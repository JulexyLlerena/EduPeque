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

-- Catálogo de insignias del módulo infantil
INSERT INTO insignias (codigo, nombre, descripcion, icono, color_tema)
VALUES
  ('GRAN_COMPANERO', 'Gran compañero', 'Completó su primera misión de convivencia y trabajo en equipo.', 'star', 'yellow'),
  ('CORAZON_AMABLE', 'Corazón amable', 'Completó 3 misiones educativas con esfuerzo y alegría.', 'heart', 'mint'),
  ('EXPLORADOR_BOSQUE', 'Explorador del bosque', 'Completó una partida en El bosque de las parejas.', 'sparkles', 'lavender')
ON CONFLICT (codigo) DO UPDATE SET
  nombre = EXCLUDED.nombre,
  descripcion = EXCLUDED.descripcion,
  icono = EXCLUDED.icono,
  color_tema = EXCLUDED.color_tema;

-- Catálogo de misiones infantiles y hábitos en casa
INSERT INTO actividades_educativas (categoria_id, tipo, titulo, descripcion, pasos_json, puntos_recompensa, activa)
SELECT c.id, 'MISION_INFANTIL'::tipo_actividad_educativa_enum, v.titulo, v.descripcion, v.pasos::jsonb, v.puntos, TRUE
FROM (
  VALUES
    (
      'Convivencia',
      'Compartir nos hace un gran equipo',
      'Comparte un juguete y espera tu turno. ¡Cada pequeño gesto hace la diferencia!',
      '["Busca un juguete que te guste.", "Invita a alguien a jugar contigo.", "Jueguen por turnos y escúchense."]',
      15
    ),
    (
      'Autonomía',
      'Guardo mis tesoros en orden',
      'Organiza tus cuadernos o juguetes al terminar de jugar para cuidar tu espacio.',
      '["Elige un lugar para cada objeto.", "Guarda primero los materiales grandes.", "Celebra tu espacio limpio y ordenado."]',
      15
    ),
    (
      'Emociones',
      'Respiro como una flor tranquila',
      'Practica respirar lento cuando sientas enojo o nervios antes de hablar.',
      '["Inhala suave contando hasta tres.", "Sostén el aire como oliendo una flor.", "Suelta el aire despacio y cuenta cómo te sientes."]',
      15
    )
) AS v(cat_nombre, titulo, descripcion, pasos, puntos)
INNER JOIN categorias_conducta c ON c.nombre = v.cat_nombre
WHERE NOT EXISTS (
  SELECT 1 FROM actividades_educativas ae WHERE ae.titulo = v.titulo AND ae.tipo = 'MISION_INFANTIL'
);

INSERT INTO actividades_educativas (categoria_id, tipo, titulo, descripcion, pasos_json, puntos_recompensa, activa)
SELECT c.id, 'HABITO_CASA'::tipo_actividad_educativa_enum, v.titulo, v.descripcion, v.pasos::jsonb, v.puntos, TRUE
FROM (
  VALUES
    (
      'Convivencia',
      'Esperar nuestro turno',
      'Jueguen por turnos durante 10 minutos y celebren cada espera.',
      '["Elijan un juego breve de mesa o bloques.", "Turnen el uso de las piezas con calma.", "Reconozcan con palabras amables cada espera."]',
      10
    ),
    (
      'Emociones',
      'Poner nombre a lo que siento',
      'Conversen en familia sobre cómo se sintió durante el día.',
      '["Elijan un momento tranquilo al finalizar la tarde.", "Pregunten qué emoción sintió hoy y por qué.", "Validen sus emociones sin juzgar."]',
      10
    )
) AS v(cat_nombre, titulo, descripcion, pasos, puntos)
INNER JOIN categorias_conducta c ON c.nombre = v.cat_nombre
WHERE NOT EXISTS (
  SELECT 1 FROM actividades_educativas ae WHERE ae.titulo = v.titulo AND ae.tipo = 'HABITO_CASA'
);
