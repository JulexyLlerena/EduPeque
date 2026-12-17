-- EduPeque | Migración 004: Códigos numéricos de aulas, diferenciación académica,
-- cédulas/datos complementarios y respaldo de registros existentes.
-- Todas las sentencias son idempotentes, aditivas y transaccionales; conservan todos
-- los IDs y relaciones existentes (matrículas, asignaciones, conductas, DECE y códigos).

SET client_encoding = 'UTF8';

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Nuevas columnas en aulas, alumnos, usuarios y personal_dece
-- ---------------------------------------------------------------------------

ALTER TABLE aulas
  ADD COLUMN IF NOT EXISTS curso VARCHAR(60) NULL,
  ADD COLUMN IF NOT EXISTS paralelo VARCHAR(10) NULL;

ALTER TABLE alumnos
  ADD COLUMN IF NOT EXISTS cedula VARCHAR(15) NULL,
  ADD COLUMN IF NOT EXISTS genero VARCHAR(20) NULL,
  ADD COLUMN IF NOT EXISTS ciudad VARCHAR(80) NULL;

ALTER TABLE usuarios
  ADD COLUMN IF NOT EXISTS cedula VARCHAR(15) NULL;

ALTER TABLE personal_dece
  ADD COLUMN IF NOT EXISTS telefono_contacto VARCHAR(20) NULL;

-- ---------------------------------------------------------------------------
-- 2. Reemplazo de nombres decorativos de aulas existentes por códigos numéricos
--    y normalización de nivel educativo, curso, paralelo y periodo lectivo.
--    Conserva intactos todos los aulas.id y sus FKs asociadas.
-- ---------------------------------------------------------------------------

-- 2.1. Aulas iniciales existentes (id = 1 y 2) sin prefijo "AULA-"
UPDATE aulas
SET nombre = '303',
    nivel = 'Educación Inicial',
    curso = 'Inicial 1',
    paralelo = 'A',
    periodo_lectivo = '2026-2027'
WHERE id = 1
  AND (nombre = 'AULA-303' OR nombre = '303')
  AND NOT EXISTS (
    SELECT 1 FROM aulas x WHERE x.nombre = '303' AND x.periodo_lectivo = '2026-2027' AND x.id <> 1
  );

UPDATE aulas
SET nombre = '305',
    nivel = 'Educación Inicial',
    curso = 'Inicial 2',
    paralelo = 'A',
    periodo_lectivo = '2026-2027'
WHERE id = 2
  AND (nombre = 'AULA-305' OR nombre = '305')
  AND NOT EXISTS (
    SELECT 1 FROM aulas x WHERE x.nombre = '305' AND x.periodo_lectivo = '2026-2027' AND x.id <> 2
  );

-- 2.2. Mapeo determinístico de aulas decorativas existentes (2026-2027 y 2025-2026)
WITH mapeo_aulas(nombre_actual, periodo, nuevo_codigo, nuevo_nivel, nuevo_curso, nuevo_paralelo) AS (
  VALUES
    -- Periodo activo 2026-2027 (paralelo A de Inicial 1 y 2 corresponde a 303 y 305)
    ('Aula Girasoles',            '2026-2027', '101', 'Educación Inicial',        'Inicial 1',               'B'),
    ('Aula Mariposas',            '2026-2027', '102', 'Educación Inicial',        'Inicial 1',               'C'),
    ('Aula Colibríes',            '2026-2027', '103', 'Educación Inicial',        'Inicial 1',               'D'),
    ('Aula Semillitas',           '2026-2027', '104', 'Educación Inicial',        'Inicial 1',               'E'),
    ('Aula Luceros',              '2026-2027', '105', 'Educación Inicial',        'Inicial 1',               'F'),
    ('Aula Arcoiris',             '2026-2027', '106', 'Educación Inicial',        'Inicial 1',               'G'),
    ('Aula Estrellas',            '2026-2027', '201', 'Educación Inicial',        'Inicial 2',               'B'),
    ('Aula Nubes',                '2026-2027', '202', 'Educación Inicial',        'Inicial 2',               'C'),
    ('Aula Cometas',              '2026-2027', '203', 'Educación Inicial',        'Inicial 2',               'D'),
    ('Aula Abejitas',             '2026-2027', '204', 'Educación Inicial',        'Inicial 2',               'E'),
    ('Aula Pequeños Exploradores','2026-2027', '205', 'Educación Inicial',        'Inicial 2',               'F'),
    ('Aula Bosque Encantado',     '2026-2027', '206', 'Educación Inicial',        'Inicial 2',               'G'),
    ('Aula Rayitos de Sol',       '2026-2027', '207', 'Educación Inicial',        'Inicial 2',               'H'),
    ('Aula Caracoles',            '2026-2027', '208', 'Educación Inicial',        'Inicial 2',               'I'),
    ('Aula Horizontes',           '2026-2027', '401', 'Educación General Básica', '1.º EGB (Preparatoria)',  'A'),
    ('Aula Pioneros',             '2026-2027', '402', 'Educación General Básica', '1.º EGB (Preparatoria)',  'B'),
    ('Aula Aventureros',          '2026-2027', '403', 'Educación General Básica', '1.º EGB (Preparatoria)',  'C'),
    ('Aula Creadores',            '2026-2027', '404', 'Educación General Básica', '1.º EGB (Preparatoria)',  'D'),
    ('Aula Descubridores',        '2026-2027', '405', 'Educación General Básica', '1.º EGB (Preparatoria)',  'E'),
    ('Aula Talentos',             '2026-2027', '406', 'Educación General Básica', '1.º EGB (Preparatoria)',  'F'),
    -- Periodo histórico 2025-2026
    ('Aula Girasoles',            '2025-2026', '101', 'Educación Inicial',        'Inicial 1',               'A'),
    ('Aula Mariposas',            '2025-2026', '102', 'Educación Inicial',        'Inicial 1',               'B'),
    ('Aula Colibríes',            '2025-2026', '103', 'Educación Inicial',        'Inicial 1',               'C'),
    ('Aula Estrellas',            '2025-2026', '201', 'Educación Inicial',        'Inicial 2',               'A'),
    ('Aula Nubes',                '2025-2026', '202', 'Educación Inicial',        'Inicial 2',               'B'),
    ('Aula Cometas',              '2025-2026', '203', 'Educación Inicial',        'Inicial 2',               'C'),
    ('Aula Abejitas',             '2025-2026', '204', 'Educación Inicial',        'Inicial 2',               'D'),
    ('Aula Horizontes',           '2025-2026', '401', 'Educación General Básica', '1.º EGB (Preparatoria)',  'A'),
    ('Aula Pioneros',             '2025-2026', '402', 'Educación General Básica', '1.º EGB (Preparatoria)',  'B'),
    ('Aula Aventureros',          '2025-2026', '403', 'Educación General Básica', '1.º EGB (Preparatoria)',  'C')
)
UPDATE aulas a
SET nombre = m.nuevo_codigo,
    nivel = m.nuevo_nivel,
    curso = m.nuevo_curso,
    paralelo = m.nuevo_paralelo
FROM mapeo_aulas m
WHERE a.nombre = m.nombre_actual
  AND a.periodo_lectivo = m.periodo
  AND NOT EXISTS (
    SELECT 1 FROM aulas x
    WHERE x.nombre = m.nuevo_codigo
      AND x.periodo_lectivo = m.periodo
      AND x.id <> a.id
  );

-- 2.3. Respaldo genérico para cualquier otra aula existente con nombre no numérico
--      o sin curso/paralelo asignado
DO $$
DECLARE
  v_aula RECORD;
  v_codigo_num INTEGER;
  v_codigo_txt VARCHAR(80);
  v_nivel VARCHAR(50);
  v_curso VARCHAR(60);
  v_paralelo VARCHAR(10);
  v_letters TEXT[] := ARRAY['A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z'];
  v_idx INTEGER;
BEGIN
  FOR v_aula IN
    SELECT id, nombre, nivel, curso, paralelo, periodo_lectivo
    FROM aulas
    WHERE nombre !~ '^\d{3,6}$'
       OR curso IS NULL OR TRIM(curso) = ''
       OR paralelo IS NULL OR TRIM(paralelo) = ''
    ORDER BY id
  LOOP
    -- Normalizar nivel educativo y curso a partir del valor existente
    IF COALESCE(v_aula.curso, '') <> '' THEN
      v_curso := TRIM(v_aula.curso);
    ELSIF v_aula.nivel ILIKE '%1%' OR v_aula.nivel ILIKE '%01%' THEN
      v_curso := 'Inicial 1';
    ELSIF v_aula.nivel ILIKE '%2%' OR v_aula.nivel ILIKE '%02%' THEN
      v_curso := 'Inicial 2';
    ELSIF v_aula.nivel ILIKE '%preparatoria%' OR v_aula.nivel ILIKE '%egb%' THEN
      v_curso := '1.º EGB (Preparatoria)';
    ELSE
      v_curso := TRIM(v_aula.nivel);
    END IF;

    IF v_curso ILIKE '%Preparatoria%' OR v_curso ILIKE '%EGB%' THEN
      v_nivel := 'Educación General Básica';
    ELSE
      v_nivel := 'Educación Inicial';
    END IF;

    -- Asegurar código numérico único en el periodo lectivo
    IF v_aula.nombre ~ '^\d{3,6}$' THEN
      v_codigo_txt := TRIM(v_aula.nombre);
    ELSE
      v_codigo_num := 501;
      WHILE EXISTS (
        SELECT 1 FROM aulas x
        WHERE x.nombre = v_codigo_num::VARCHAR
          AND x.periodo_lectivo = v_aula.periodo_lectivo
          AND x.id <> v_aula.id
      ) LOOP
        v_codigo_num := v_codigo_num + 1;
      END LOOP;
      v_codigo_txt := v_codigo_num::VARCHAR;
    END IF;

    -- Asegurar paralelo único para (curso, paralelo, periodo_lectivo)
    IF COALESCE(TRIM(v_aula.paralelo), '') <> '' THEN
      v_paralelo := UPPER(TRIM(v_aula.paralelo));
    ELSE
      v_paralelo := NULL;
      FOR v_idx IN 1..array_length(v_letters, 1) LOOP
        IF NOT EXISTS (
          SELECT 1 FROM aulas x
          WHERE LOWER(TRIM(COALESCE(x.curso, ''))) = LOWER(v_curso)
            AND UPPER(TRIM(COALESCE(x.paralelo, ''))) = v_letters[v_idx]
            AND LOWER(TRIM(x.periodo_lectivo)) = LOWER(TRIM(v_aula.periodo_lectivo))
            AND x.id <> v_aula.id
        ) THEN
          v_paralelo := v_letters[v_idx];
          EXIT;
        END IF;
      END LOOP;
      IF v_paralelo IS NULL THEN
        v_paralelo := 'Z' || v_aula.id::TEXT;
      END IF;
    END IF;

    UPDATE aulas
    SET nombre = v_codigo_txt,
        nivel = v_nivel,
        curso = v_curso,
        paralelo = v_paralelo
    WHERE id = v_aula.id;
  END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- 3. Completar registros antiguos de alumnos, usuarios, docentes y personal DECE
--    sin sobrescribir valores válidos existentes.
-- ---------------------------------------------------------------------------

DO $$
DECLARE
  v_provincias TEXT[] := ARRAY['12','17','09','01','13','18','06','11'];
  v_ciudades   TEXT[] := ARRAY['Quevedo','Quito','Guayaquil','Cuenca','Manta','Ambato','Riobamba','Loja'];
  v_fem_names  TEXT[] := ARRAY[
    'adriana','ana','andrea','antonella','ariana','camila','carolina','daniela',
    'doménica','domenica','elena','emilia','fernanda','gabriela','isabella',
    'juliana','lucía','lucia','mariana','martina','mía','mia','natalia',
    'paula','renata','salomé','salome','samantha','sara','scarlet','sofía',
    'sofia','valentina','valeria','victoria','zoe'
  ];
  v_masc_names TEXT[] := ARRAY[
    'adrián','adrian','alejandro','andrés','andres','benjamín','benjamin',
    'carlos','cristian','daniel','david','diego','eduardo','emiliano',
    'esteban','felipe','fernando','gabriel','isaac','joaquín','joaquin',
    'josué','josue','julián','julian','leonardo','lucas','martín','martin',
    'mateo','matías','matias','nicolás','nicolas','pablo','samuel',
    'sebastián','sebastian','thiago','tomás','tomas'
  ];
  v_rec RECORD;
  v_idx_prov INTEGER;
  v_base9 TEXT;
  v_sum INTEGER;
  v_dig INTEGER;
  v_pos INTEGER;
  v_check INTEGER;
  v_cedula VARCHAR(15);
  v_first_name TEXT;
  v_genero VARCHAR(20);
  v_ciudad VARCHAR(80);
  v_offset BIGINT;
  v_tel VARCHAR(20);
BEGIN
  -- 3.1. Completar alumnos (cédula ecuatoriana módulo 10, género y ciudad)
  FOR v_rec IN
    SELECT id, nombres, cedula, genero, ciudad
    FROM alumnos
    WHERE cedula IS NULL OR TRIM(cedula) = ''
       OR genero IS NULL OR TRIM(genero) = ''
       OR ciudad IS NULL OR TRIM(ciudad) = ''
    ORDER BY id
  LOOP
    v_idx_prov := ((v_rec.id % array_length(v_provincias, 1)) + 1)::INTEGER;
    v_ciudad := CASE
      WHEN v_rec.ciudad IS NOT NULL AND TRIM(v_rec.ciudad) <> '' THEN TRIM(v_rec.ciudad)
      ELSE v_ciudades[v_idx_prov]
    END;

    -- Género inferido del primer nombre si falta
    IF v_rec.genero IS NOT NULL AND TRIM(v_rec.genero) <> '' THEN
      v_genero := TRIM(v_rec.genero);
    ELSE
      v_first_name := LOWER(SPLIT_PART(TRIM(v_rec.nombres), ' ', 1));
      IF v_first_name = ANY(v_fem_names) THEN
        v_genero := 'Femenino';
      ELSIF v_first_name = ANY(v_masc_names) THEN
        v_genero := 'Masculino';
      ELSE
        v_genero := NULL;
      END IF;
    END IF;

    -- Cédula ecuatoriana válida (módulo 10) solo si falta
    IF v_rec.cedula IS NOT NULL AND TRIM(v_rec.cedula) <> '' THEN
      v_cedula := TRIM(v_rec.cedula);
    ELSE
      v_offset := v_rec.id;
      LOOP
        v_base9 := v_provincias[v_idx_prov]
          || ((v_offset / 900000) % 5)::TEXT
          || LPAD(((10000 + v_offset) % 1000000)::TEXT, 6, '0');
        v_sum := 0;
        FOR v_pos IN 1..9 LOOP
          v_dig := SUBSTRING(v_base9 FROM v_pos FOR 1)::INTEGER;
          IF (v_pos % 2) = 1 THEN
            v_dig := v_dig * 2;
            IF v_dig >= 10 THEN
              v_dig := v_dig - 9;
            END IF;
          END IF;
          v_sum := v_sum + v_dig;
        END LOOP;
        v_check := (10 - (v_sum % 10)) % 10;
        v_cedula := v_base9 || v_check::TEXT;

        EXIT WHEN NOT EXISTS (
          SELECT 1 FROM alumnos a2 WHERE TRIM(a2.cedula) = v_cedula AND a2.id <> v_rec.id
        ) AND NOT EXISTS (
          SELECT 1 FROM usuarios u2 WHERE TRIM(u2.cedula) = v_cedula
        );
        v_offset := v_offset + 1000;
      END LOOP;
    END IF;

    UPDATE alumnos
    SET cedula = v_cedula,
        genero = v_genero,
        ciudad = v_ciudad
    WHERE id = v_rec.id;
  END LOOP;

  -- 3.2. Completar usuarios (docentes, personal_dece, representantes) con cédula
  FOR v_rec IN
    SELECT id, cedula
    FROM usuarios
    WHERE cedula IS NULL OR TRIM(cedula) = ''
    ORDER BY id
  LOOP
    v_idx_prov := ((v_rec.id % array_length(v_provincias, 1)) + 1)::INTEGER;
    v_offset := v_rec.id;
    LOOP
      -- Tercer dígito = 5 para evitar colisión con rango 0..4 de alumnos
      v_base9 := v_provincias[v_idx_prov]
        || '5'
        || LPAD(((10000 + v_offset) % 1000000)::TEXT, 6, '0');
      v_sum := 0;
      FOR v_pos IN 1..9 LOOP
        v_dig := SUBSTRING(v_base9 FROM v_pos FOR 1)::INTEGER;
        IF (v_pos % 2) = 1 THEN
          v_dig := v_dig * 2;
          IF v_dig >= 10 THEN
            v_dig := v_dig - 9;
          END IF;
        END IF;
        v_sum := v_sum + v_dig;
      END LOOP;
      v_check := (10 - (v_sum % 10)) % 10;
      v_cedula := v_base9 || v_check::TEXT;

      EXIT WHEN NOT EXISTS (
        SELECT 1 FROM usuarios u2 WHERE TRIM(u2.cedula) = v_cedula AND u2.id <> v_rec.id
      ) AND NOT EXISTS (
        SELECT 1 FROM alumnos a2 WHERE TRIM(a2.cedula) = v_cedula
      );
      v_offset := v_offset + 1000;
    END LOOP;

    UPDATE usuarios
    SET cedula = v_cedula
    WHERE id = v_rec.id;
  END LOOP;

  -- 3.3. Completar docentes sin teléfono o especialidad
  FOR v_rec IN
    SELECT id, telefono_contacto, especialidad
    FROM docentes
    WHERE telefono_contacto IS NULL OR TRIM(telefono_contacto) = ''
       OR especialidad IS NULL OR TRIM(especialidad) = ''
    ORDER BY id
  LOOP
    v_tel := CASE
      WHEN v_rec.telefono_contacto IS NOT NULL AND TRIM(v_rec.telefono_contacto) <> ''
        THEN TRIM(v_rec.telefono_contacto)
      ELSE '09' || LPAD((81000000 + v_rec.id)::TEXT, 8, '0')
    END;

    UPDATE docentes
    SET telefono_contacto = v_tel,
        especialidad = COALESCE(NULLIF(TRIM(especialidad), ''), 'Educación Inicial')
    WHERE id = v_rec.id;
  END LOOP;

  -- 3.4. Completar personal_dece sin teléfono de contacto
  FOR v_rec IN
    SELECT id, telefono_contacto
    FROM personal_dece
    WHERE telefono_contacto IS NULL OR TRIM(telefono_contacto) = ''
    ORDER BY id
  LOOP
    UPDATE personal_dece
    SET telefono_contacto = '09' || LPAD((91000000 + v_rec.id)::TEXT, 8, '0')
    WHERE id = v_rec.id;
  END LOOP;

  -- 3.5. Completar representantes sin teléfono de contacto (si hubiera)
  FOR v_rec IN
    SELECT id, telefono_contacto
    FROM representantes
    WHERE telefono_contacto IS NULL OR TRIM(telefono_contacto) = ''
    ORDER BY id
  LOOP
    UPDATE representantes
    SET telefono_contacto = '09' || LPAD((85000000 + v_rec.id)::TEXT, 8, '0')
    WHERE id = v_rec.id;
  END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- 4. Índices únicos y de búsqueda tras el saneamiento de registros existentes
-- ---------------------------------------------------------------------------

CREATE UNIQUE INDEX IF NOT EXISTS uq_aulas_curso_paralelo_periodo
  ON aulas (LOWER(TRIM(curso)), UPPER(TRIM(paralelo)), LOWER(TRIM(periodo_lectivo)))
  WHERE curso IS NOT NULL AND TRIM(curso) <> ''
    AND paralelo IS NOT NULL AND TRIM(paralelo) <> '';

CREATE INDEX IF NOT EXISTS idx_aulas_nivel_curso_paralelo
  ON aulas (nivel, curso, paralelo, activa);

CREATE UNIQUE INDEX IF NOT EXISTS uq_alumnos_cedula
  ON alumnos (TRIM(cedula))
  WHERE cedula IS NOT NULL AND TRIM(cedula) <> '';

CREATE INDEX IF NOT EXISTS idx_alumnos_cedula
  ON alumnos (cedula)
  WHERE cedula IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_cedula
  ON usuarios (TRIM(cedula))
  WHERE cedula IS NOT NULL AND TRIM(cedula) <> '';

-- ---------------------------------------------------------------------------
-- 5. Actualizar fn_consolidado_dece_por_aula conservando permisos para edupeque_app
-- ---------------------------------------------------------------------------

DROP FUNCTION IF EXISTS fn_consolidado_dece_por_aula(VARCHAR);

CREATE OR REPLACE FUNCTION fn_consolidado_dece_por_aula(p_periodo_lectivo VARCHAR DEFAULT NULL)
RETURNS TABLE (
  aula_id BIGINT,
  aula_nombre VARCHAR,
  aula_nivel VARCHAR,
  aula_curso VARCHAR,
  aula_paralelo VARCHAR,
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
    SELECT a.id, a.nombre, a.nivel, a.curso, a.paralelo, a.periodo_lectivo
    FROM aulas a
    WHERE a.activa = TRUE
      AND (c_periodo IS NULL OR a.periodo_lectivo = c_periodo)
    ORDER BY a.nivel ASC, a.curso ASC NULLS LAST, a.paralelo ASC NULLS LAST, a.nombre ASC;
BEGIN
  OPEN cur_aulas(p_periodo_lectivo);
  LOOP
    FETCH cur_aulas INTO v_aula;
    EXIT WHEN NOT FOUND;

    aula_id := v_aula.id;
    aula_nombre := v_aula.nombre;
    aula_nivel := v_aula.nivel;
    aula_curso := v_aula.curso;
    aula_paralelo := v_aula.paralelo;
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

GRANT EXECUTE ON FUNCTION fn_consolidado_dece_por_aula(VARCHAR) TO edupeque_app;

COMMIT;
