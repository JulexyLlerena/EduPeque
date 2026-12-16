-- EduPeque | Migración 002: Catálogos educativos del sistema, insignias automáticas y reportes
-- IMPORTANTE: Solo contiene catálogos estáticos del prototipo (cero datos personales) e idempotencia total.

-- ---------------------------------------------------------------------------
-- 1. Catálogos estáticos del prototipo (hábitos en casa, misiones e insignias)
-- ---------------------------------------------------------------------------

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

-- ---------------------------------------------------------------------------
-- 2. Trigger de desbloqueo automático de insignias infantiles
-- ---------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION fn_evaluar_insignias_alumno(p_alumno_id BIGINT)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
  v_misiones_completadas INTEGER := 0;
  v_juegos_completados INTEGER := 0;
  v_insignia_id SMALLINT;
  v_nuevas INTEGER := 0;
BEGIN
  SELECT COUNT(*)::INTEGER INTO v_misiones_completadas
  FROM progreso_actividades_alumno
  WHERE alumno_id = p_alumno_id AND estado = 'COMPLETADA';

  SELECT COUNT(*)::INTEGER INTO v_juegos_completados
  FROM resultados_juegos
  WHERE alumno_id = p_alumno_id AND completado = TRUE;

  IF v_misiones_completadas >= 1 THEN
    SELECT id INTO v_insignia_id FROM insignias WHERE codigo = 'GRAN_COMPANERO' LIMIT 1;
    IF v_insignia_id IS NOT NULL THEN
      INSERT INTO insignias_alumno (alumno_id, insignia_id)
      VALUES (p_alumno_id, v_insignia_id)
      ON CONFLICT (alumno_id, insignia_id) DO NOTHING;
      IF FOUND THEN
        v_nuevas := v_nuevas + 1;
      END IF;
    END IF;
  END IF;

  IF v_misiones_completadas >= 3 THEN
    SELECT id INTO v_insignia_id FROM insignias WHERE codigo = 'CORAZON_AMABLE' LIMIT 1;
    IF v_insignia_id IS NOT NULL THEN
      INSERT INTO insignias_alumno (alumno_id, insignia_id)
      VALUES (p_alumno_id, v_insignia_id)
      ON CONFLICT (alumno_id, insignia_id) DO NOTHING;
      IF FOUND THEN
        v_nuevas := v_nuevas + 1;
      END IF;
    END IF;
  END IF;

  IF v_juegos_completados >= 1 THEN
    SELECT id INTO v_insignia_id FROM insignias WHERE codigo = 'EXPLORADOR_BOSQUE' LIMIT 1;
    IF v_insignia_id IS NOT NULL THEN
      INSERT INTO insignias_alumno (alumno_id, insignia_id)
      VALUES (p_alumno_id, v_insignia_id)
      ON CONFLICT (alumno_id, insignia_id) DO NOTHING;
      IF FOUND THEN
        v_nuevas := v_nuevas + 1;
      END IF;
    END IF;
  END IF;

  RETURN v_nuevas;
END;
$$;

CREATE OR REPLACE FUNCTION fn_trg_evaluar_insignias()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_TABLE_NAME = 'progreso_actividades_alumno' THEN
    IF NEW.estado = 'COMPLETADA' THEN
      PERFORM fn_evaluar_insignias_alumno(NEW.alumno_id);
    END IF;
  ELSIF TG_TABLE_NAME = 'resultados_juegos' THEN
    IF NEW.completado = TRUE THEN
      PERFORM fn_evaluar_insignias_alumno(NEW.alumno_id);
    END IF;
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_progreso_desbloquea_insignias ON progreso_actividades_alumno;
CREATE TRIGGER trg_progreso_desbloquea_insignias
  AFTER INSERT OR UPDATE ON progreso_actividades_alumno
  FOR EACH ROW
  EXECUTE FUNCTION fn_trg_evaluar_insignias();

DROP TRIGGER IF EXISTS trg_juego_desbloquea_insignias ON resultados_juegos;
CREATE TRIGGER trg_juego_desbloquea_insignias
  AFTER INSERT ON resultados_juegos
  FOR EACH ROW
  EXECUTE FUNCTION fn_trg_evaluar_insignias();

GRANT EXECUTE ON FUNCTION fn_evaluar_insignias_alumno(BIGINT) TO edupeque_app;
GRANT EXECUTE ON FUNCTION fn_trg_evaluar_insignias() TO edupeque_app;
