-- EduPeque | Migración 001: Fortalecimiento de integridad, concurrencia, funciones, SP y triggers en PostgreSQL 17
-- Todas las sentencias son idempotentes y aditivas sobre el esquema existente.

-- ---------------------------------------------------------------------------
-- 1. Índices únicos parciales, índices de rendimiento y restricciones CHECK
-- ---------------------------------------------------------------------------

-- Garantiza que un alumno tenga como máximo una matrícula ACTIVA a la vez (control ante concurrencia).
CREATE UNIQUE INDEX IF NOT EXISTS uq_matriculas_alumno_activa
  ON matriculas (alumno_id)
  WHERE estado = 'ACTIVA';

-- Garantiza que un alumno tenga como máximo un caso DECE abierto (PENDIENTE_REVISION o EN_ACOMPANAMIENTO).
CREATE UNIQUE INDEX IF NOT EXISTS uq_seguimientos_dece_alumno_activo
  ON seguimientos_dece (alumno_id)
  WHERE estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO');

-- Optimiza consultas de vigencia y expiración únicamente sobre códigos activos.
CREATE INDEX IF NOT EXISTS idx_codigos_activos_expiracion
  ON codigos_invitacion (fecha_expiracion)
  WHERE estado = 'ACTIVO';

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'chk_codigos_expiracion_valida'
  ) THEN
    ALTER TABLE codigos_invitacion
      ADD CONSTRAINT chk_codigos_expiracion_valida CHECK (fecha_expiracion > created_at);
  END IF;
END $$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'chk_resultados_juegos_estrellas'
  ) THEN
    ALTER TABLE resultados_juegos
      ADD CONSTRAINT chk_resultados_juegos_estrellas CHECK (estrellas BETWEEN 1 AND 3);
  END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 2. Funciones reutilizables (FN)
-- ---------------------------------------------------------------------------

-- Calcula la edad en años completos del alumno de forma consistente en todos los módulos.
CREATE OR REPLACE FUNCTION fn_calcular_edad_alumno(p_fecha_nacimiento DATE)
RETURNS INTEGER
LANGUAGE SQL
STABLE
AS $$
  SELECT EXTRACT(YEAR FROM AGE(CURRENT_DATE, p_fecha_nacimiento))::INTEGER;
$$;

-- Marca como VENCIDO los códigos ACTIVO cuya fecha de expiración ya pasó.
CREATE OR REPLACE FUNCTION fn_expirar_codigos_vencidos()
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
  v_actualizados INTEGER := 0;
BEGIN
  UPDATE codigos_invitacion
  SET estado = 'VENCIDO'
  WHERE estado = 'ACTIVO'
    AND fecha_expiracion < NOW();

  GET DIAGNOSTICS v_actualizados = ROW_COUNT;
  RETURN v_actualizados;
END;
$$;

-- Consolidado DECE por aula utilizando un cursor explícito sobre las aulas activas.
CREATE OR REPLACE FUNCTION fn_consolidado_dece_por_aula(p_periodo_lectivo VARCHAR DEFAULT NULL)
RETURNS TABLE (
  aula_id BIGINT,
  aula_nombre VARCHAR,
  aula_nivel VARCHAR,
  periodo_lectivo VARCHAR,
  total_casos BIGINT,
  pendientes_revision BIGINT,
  en_acompanamiento BIGINT,
  cerrados BIGINT,
  promedio_puntaje NUMERIC(4, 1)
)
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
  v_aula RECORD;
  cur_aulas CURSOR (c_periodo VARCHAR) FOR
    SELECT a.id, a.nombre, a.nivel, a.periodo_lectivo
    FROM aulas a
    WHERE a.activa = TRUE
      AND (c_periodo IS NULL OR a.periodo_lectivo = c_periodo)
    ORDER BY a.nivel ASC, a.nombre ASC;
BEGIN
  OPEN cur_aulas(p_periodo_lectivo);
  LOOP
    FETCH cur_aulas INTO v_aula;
    EXIT WHEN NOT FOUND;

    aula_id := v_aula.id;
    aula_nombre := v_aula.nombre;
    aula_nivel := v_aula.nivel;
    periodo_lectivo := v_aula.periodo_lectivo;

    SELECT
      COUNT(DISTINCT sd.id),
      COUNT(DISTINCT CASE WHEN sd.estado = 'PENDIENTE_REVISION' THEN sd.id END),
      COUNT(DISTINCT CASE WHEN sd.estado = 'EN_ACOMPANAMIENTO' THEN sd.id END),
      COUNT(DISTINCT CASE WHEN sd.estado = 'CERRADO' THEN sd.id END),
      ROUND(AVG(rc.puntaje), 1)
    INTO
      total_casos,
      pendientes_revision,
      en_acompanamiento,
      cerrados,
      promedio_puntaje
    FROM seguimientos_dece sd
    INNER JOIN alumnos al ON al.id = sd.alumno_id AND al.activo = TRUE
    INNER JOIN matriculas m ON m.alumno_id = al.id AND m.estado = 'ACTIVA'
    LEFT JOIN registros_conducta rc ON rc.id = sd.ultimo_registro_id
    WHERE m.aula_id = v_aula.id;

    RETURN NEXT;
  END LOOP;
  CLOSE cur_aulas;
END;
$$;

-- ---------------------------------------------------------------------------
-- 3. Triggers adicionales de negocio y consistencia
-- ---------------------------------------------------------------------------

-- Cuando una observación interna del DECE se registra sobre un caso PENDIENTE_REVISION,
-- avanza automáticamente a EN_ACOMPANAMIENTO.
CREATE OR REPLACE FUNCTION fn_avanzar_seguimiento_dece_observado()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  UPDATE seguimientos_dece
  SET estado = 'EN_ACOMPANAMIENTO'
  WHERE id = NEW.seguimiento_id
    AND estado = 'PENDIENTE_REVISION';
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_observacion_dece_auto_acompanamiento ON observaciones_dece;
CREATE TRIGGER trg_observacion_dece_auto_acompanamiento
  AFTER INSERT ON observaciones_dece
  FOR EACH ROW
  EXECUTE FUNCTION fn_avanzar_seguimiento_dece_observado();

-- Sella fecha_completado automáticamente al marcar una actividad infantil como COMPLETADA.
CREATE OR REPLACE FUNCTION fn_sellar_progreso_completado()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  IF NEW.estado = 'COMPLETADA' AND NEW.fecha_completado IS NULL THEN
    NEW.fecha_completado := CURRENT_TIMESTAMP;
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_progreso_actividad_completado ON progreso_actividades_alumno;
CREATE TRIGGER trg_progreso_actividad_completado
  BEFORE INSERT OR UPDATE ON progreso_actividades_alumno
  FOR EACH ROW
  EXECUTE FUNCTION fn_sellar_progreso_completado();

-- ---------------------------------------------------------------------------
-- 4. Procedimientos almacenados transaccionales (SP) con control de concurrencia
-- ---------------------------------------------------------------------------

-- Matrícula segura con bloqueo de fila (FOR UPDATE) sobre alumno y aula para evitar
-- sobrecupo por solicitudes concurrentes.
CREATE OR REPLACE PROCEDURE sp_matricular_alumno_seguro(
  IN p_alumno_id BIGINT,
  IN p_aula_id BIGINT,
  INOUT out_matricula_id BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
DECLARE
  v_alumno_activo BOOLEAN;
  v_aula RECORD;
  v_activos_en_aula INTEGER;
  v_existente_id BIGINT;
BEGIN
  SELECT activo INTO v_alumno_activo
  FROM alumnos
  WHERE id = p_alumno_id
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'Alumno no encontrado.' USING ERRCODE = 'EP404';
  END IF;

  IF NOT v_alumno_activo THEN
    RAISE EXCEPTION 'No se puede matricular a un alumno inactivo.' USING ERRCODE = 'EP409';
  END IF;

  SELECT id, nombre, capacidad, activa INTO v_aula
  FROM aulas
  WHERE id = p_aula_id
  FOR UPDATE;

  IF NOT FOUND OR NOT v_aula.activa THEN
    RAISE EXCEPTION 'El aula seleccionada no existe o está inactiva.' USING ERRCODE = 'EP404';
  END IF;

  SELECT id INTO v_existente_id
  FROM matriculas
  WHERE alumno_id = p_alumno_id AND aula_id = p_aula_id AND estado = 'ACTIVA'
  LIMIT 1;

  IF v_existente_id IS NOT NULL THEN
    out_matricula_id := v_existente_id;
    RETURN;
  END IF;

  IF v_aula.capacidad IS NOT NULL THEN
    SELECT COUNT(DISTINCT m.alumno_id)::INTEGER INTO v_activos_en_aula
    FROM matriculas m
    INNER JOIN alumnos al ON al.id = m.alumno_id
    WHERE m.aula_id = p_aula_id
      AND m.estado = 'ACTIVA'
      AND al.activo = TRUE
      AND m.alumno_id <> p_alumno_id;

    IF v_activos_en_aula >= v_aula.capacidad THEN
      RAISE EXCEPTION 'El aula % alcanzó su capacidad máxima (%).', v_aula.nombre, v_aula.capacidad
        USING ERRCODE = 'EP409';
    END IF;
  END IF;

  UPDATE matriculas
  SET estado = 'FINALIZADA'
  WHERE alumno_id = p_alumno_id AND estado = 'ACTIVA';

  INSERT INTO matriculas (alumno_id, aula_id, fecha_matricula, estado)
  VALUES (p_alumno_id, p_aula_id, CURRENT_DATE, 'ACTIVA')
  RETURNING id INTO out_matricula_id;
END;
$$;

-- Registra una conducta y deriva/actualiza el caso DECE atómicamente usando el índice único parcial.
CREATE OR REPLACE PROCEDURE sp_registrar_conducta_y_derivacion(
  IN p_alumno_id BIGINT,
  IN p_aula_id BIGINT,
  IN p_docente_id BIGINT,
  IN p_categoria_id SMALLINT,
  IN p_puntaje SMALLINT,
  IN p_observacion VARCHAR(500),
  IN p_requiere_seguimiento_dece BOOLEAN,
  IN p_fecha_registro TIMESTAMPTZ DEFAULT NULL,
  INOUT out_registro_id BIGINT DEFAULT NULL,
  INOUT out_seguimiento_id BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
  INSERT INTO registros_conducta (
    alumno_id,
    aula_id,
    docente_id,
    categoria_id,
    puntaje,
    observacion,
    requiere_seguimiento_dece,
    fecha_registro
  )
  VALUES (
    p_alumno_id,
    p_aula_id,
    p_docente_id,
    p_categoria_id,
    p_puntaje,
    p_observacion,
    COALESCE(p_requiere_seguimiento_dece, FALSE),
    COALESCE(p_fecha_registro, NOW())
  )
  RETURNING id INTO out_registro_id;

  IF COALESCE(p_requiere_seguimiento_dece, FALSE) THEN
    INSERT INTO seguimientos_dece (alumno_id, ultimo_registro_id, estado)
    VALUES (p_alumno_id, out_registro_id, 'PENDIENTE_REVISION')
    ON CONFLICT (alumno_id)
      WHERE estado IN ('PENDIENTE_REVISION', 'EN_ACOMPANAMIENTO')
    DO UPDATE SET
      ultimo_registro_id = EXCLUDED.ultimo_registro_id
    RETURNING id INTO out_seguimiento_id;
  END IF;
END;
$$;

-- Canjea un código de invitación de 8 caracteres de forma atómica (bloqueo FOR UPDATE)
-- para impedir doble uso concurrente y crear la vinculación familiar.
CREATE OR REPLACE PROCEDURE sp_vincular_representante_por_codigo(
  IN p_representante_id BIGINT,
  IN p_codigo CHAR(8),
  IN p_parentesco VARCHAR(40) DEFAULT 'Representante',
  INOUT out_alumno_id BIGINT DEFAULT NULL,
  INOUT out_vinculacion_id BIGINT DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
DECLARE
  v_code RECORD;
  v_alumno_activo BOOLEAN;
BEGIN
  PERFORM fn_expirar_codigos_vencidos();

  SELECT id, alumno_id, estado, fecha_expiracion INTO v_code
  FROM codigos_invitacion
  WHERE codigo = UPPER(TRIM(p_codigo))
  FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'El código no es válido o no existe.' USING ERRCODE = 'EP404';
  END IF;

  IF v_code.estado = 'USADO' THEN
    RAISE EXCEPTION 'Este código ya fue utilizado.' USING ERRCODE = 'EP409';
  END IF;

  IF v_code.estado = 'REVOCADO' THEN
    RAISE EXCEPTION 'Este código fue revocado por el docente.' USING ERRCODE = 'EP409';
  END IF;

  IF v_code.estado = 'VENCIDO' OR v_code.fecha_expiracion < NOW() THEN
    UPDATE codigos_invitacion SET estado = 'VENCIDO' WHERE id = v_code.id;
    RAISE EXCEPTION 'El código ha vencido. Solicita una nueva invitación al docente.'
      USING ERRCODE = 'EP409';
  END IF;

  SELECT activo INTO v_alumno_activo FROM alumnos WHERE id = v_code.alumno_id;
  IF NOT FOUND OR NOT v_alumno_activo THEN
    RAISE EXCEPTION 'El alumno asociado al código no está activo.' USING ERRCODE = 'EP404';
  END IF;

  UPDATE codigos_invitacion
  SET estado = 'USADO',
      usado_por_representante_id = p_representante_id,
      fecha_uso = NOW()
  WHERE id = v_code.id;

  INSERT INTO vinculaciones_familiares (
    representante_id,
    alumno_id,
    codigo_invitacion_id,
    parentesco,
    activa,
    fecha_vinculacion
  )
  VALUES (
    p_representante_id,
    v_code.alumno_id,
    v_code.id,
    COALESCE(NULLIF(TRIM(p_parentesco), ''), 'Representante'),
    TRUE,
    NOW()
  )
  ON CONFLICT (representante_id, alumno_id) DO UPDATE SET
    codigo_invitacion_id = EXCLUDED.codigo_invitacion_id,
    parentesco = EXCLUDED.parentesco,
    activa = TRUE
  RETURNING id INTO out_vinculacion_id;

  out_alumno_id := v_code.alumno_id;
END;
$$;

-- Permisos para el usuario de aplicación con privilegios mínimos
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO edupeque_app;
GRANT EXECUTE ON ALL PROCEDURES IN SCHEMA public TO edupeque_app;
