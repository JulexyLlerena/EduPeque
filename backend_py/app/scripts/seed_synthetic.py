import random
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import hash_password

SEED_MARKER_EMAIL = "admin.demo@demo.edupeque.ec"
SEED_EMAIL_DOMAIN = "demo.edupeque.ec"
DEFAULT_TEST_PASSWORD = "EduPeque#2026"
TARGET_TOTAL_NEW_RECORDS = 10_000
INVITATION_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
AVATARS = ("menta", "violeta", "sol", "coral", "melocoton", "lila", "cielo")

FIRST_NAMES_MALE = (
    "Mateo", "Sebastián", "Emiliano", "Nicolás", "Thiago", "Samuel", "Alejandro",
    "Joaquín", "Gabriel", "Martín", "Lucas", "Tomás", "Andrés", "Diego", "Julián",
    "Benjamín", "Adrián", "Daniel", "Felipe", "Esteban", "Leonardo", "Cristian",
    "Matías", "David", "Isaac", "Josué", "Fernando", "Eduardo", "Carlos", "Pablo",
)

FIRST_NAMES_FEMALE = (
    "Sofía", "Valentina", "Isabella", "Camila", "Lucía", "Victoria", "Martina",
    "Antonella", "Emilia", "Samantha", "Gabriela", "Doménica", "Salomé", "Paula",
    "Daniela", "Valeria", "Renata", "Ariana", "Andrea", "Natalia", "Carolina",
    "Fernanda", "Mía", "Zoe", "Elena", "Adriana", "Mariana", "Juliana", "Sara", "Ana",
)

LAST_NAMES_EC = (
    "Mendoza", "Torres", "Salazar", "Morales", "Paredes", "Cedeño", "Zambrano",
    "Vásquez", "Herrera", "Andrade", "Castillo", "Quintero", "Benítez", "Espinosa",
    "Córdova", "Jaramillo", "Villavicencio", "Alvarado", "Naranjo", "Pacheco",
    "Galarza", "Reyes", "Ortiz", "Guerrero", "Molina", "Calderón", "Chávez",
    "Montoya", "Cabrera", "Proaño", "Maldonado", "Carrión", "Sánchez", "Ramos",
    "Ponce", "Vera", "Mera", "Loor", "Acosta", "Brito", "Cárdenas", "Delgado",
)

SPECIALTIES = (
    "Educación Inicial",
    "Parvularia y Estimulación Temprana",
    "Desarrollo Infantil Integral",
    "Pedagogía Preescolar",
    "Educación Inclusiva Inicial",
)

DECE_ROLES = (
    "Coordinación DECE",
    "Psicología Educativa",
    "Orientación y Bienestar",
    "Trabajo Social Estudiantil",
)

PARENTESCOS = ("Madre", "Padre", "Representante legal", "Abuela", "Abuelo", "Tía")

AULA_DEFS_ACTIVE = (
    ("101", "Educación Inicial", "Inicial 1", "B", 28),
    ("102", "Educación Inicial", "Inicial 1", "C", 28),
    ("103", "Educación Inicial", "Inicial 1", "D", 28),
    ("104", "Educación Inicial", "Inicial 1", "E", 28),
    ("105", "Educación Inicial", "Inicial 1", "F", 28),
    ("106", "Educación Inicial", "Inicial 1", "G", 30),
    ("201", "Educación Inicial", "Inicial 2", "B", 30),
    ("202", "Educación Inicial", "Inicial 2", "C", 30),
    ("203", "Educación Inicial", "Inicial 2", "D", 30),
    ("204", "Educación Inicial", "Inicial 2", "E", 30),
    ("205", "Educación Inicial", "Inicial 2", "F", 30),
    ("206", "Educación Inicial", "Inicial 2", "G", 30),
    ("207", "Educación Inicial", "Inicial 2", "H", 30),
    ("208", "Educación Inicial", "Inicial 2", "I", 30),
    ("401", "Educación General Básica", "1.º EGB (Preparatoria)", "A", 32),
    ("402", "Educación General Básica", "1.º EGB (Preparatoria)", "B", 32),
    ("403", "Educación General Básica", "1.º EGB (Preparatoria)", "C", 32),
    ("404", "Educación General Básica", "1.º EGB (Preparatoria)", "D", 32),
    ("405", "Educación General Básica", "1.º EGB (Preparatoria)", "E", 32),
    ("406", "Educación General Básica", "1.º EGB (Preparatoria)", "F", 32),
)

AULA_DEFS_PAST = (
    ("101", "Educación Inicial", "Inicial 1", "A", 28),
    ("102", "Educación Inicial", "Inicial 1", "B", 28),
    ("103", "Educación Inicial", "Inicial 1", "C", 28),
    ("201", "Educación Inicial", "Inicial 2", "A", 30),
    ("202", "Educación Inicial", "Inicial 2", "B", 30),
    ("203", "Educación Inicial", "Inicial 2", "C", 30),
    ("204", "Educación Inicial", "Inicial 2", "D", 30),
    ("401", "Educación General Básica", "1.º EGB (Preparatoria)", "A", 30),
    ("402", "Educación General Básica", "1.º EGB (Preparatoria)", "B", 30),
    ("403", "Educación General Básica", "1.º EGB (Preparatoria)", "C", 30),
)

OBS_BY_CATEGORY = {
    1: {  # Convivencia
        5: (
            "Comparte materiales de forma espontánea y anima a sus compañeros en el juego.",
            "Respeta turnos durante la asamblea y colabora al ordenar el rincón de lectura.",
        ),
        4: (
            "Participa con respeto en actividades grupales y escucha las indicaciones.",
            "Espera su turno en la fila del patio y ayuda a un compañero con su mochila.",
        ),
        3: (
            "Logra integrarse al grupo con recordatorios amables sobre compartir juguetes.",
            "Alterna momentos de juego cooperativo y requiere guía puntual para turnarse.",
        ),
        2: (
            "Presentó dificultad para esperar su turno en el rincón de construcción.",
            "Requirió mediación docente para resolver un desacuerdo por material lúdico.",
        ),
        1: (
            "Mostró resistencia persistente al trabajo compartido; necesita acompañamiento cercano.",
            "Se aisló durante la dinámica grupal tras un conflicto por los bloques.",
        ),
    },
    2: {  # Autonomía
        5: (
            "Organiza sus pertenencias, cuida su lonchera y sigue la rutina sin apoyo.",
            "Completa las consignas gráficas con iniciativa y guarda su material al terminar.",
        ),
        4: (
            "Cumple la mayoría de las rutinas de aseo y orden con mínima orientación.",
            "Guarda su cartuchera al finalizar la actividad y mantiene su espacio limpio.",
        ),
        3: (
            "Realiza sus rutinas cotidianas cuando se le recuerda la secuencia paso a paso.",
            "Avanza en el guardado de materiales aunque se distrae con facilidad.",
        ),
        2: (
            "Necesita apoyo frecuente para iniciar sus tareas y organizar sus útiles.",
            "Requiere acompañamiento directo durante la transición entre juego y merienda.",
        ),
        1: (
            "Depende de guía constante del adulto para completar rutinas básicas de aula.",
            "No logró organizar sus materiales ni seguir la rutina inicial de la mañana.",
        ),
    },
    3: {  # Emociones
        5: (
            "Expresa con palabras lo que siente y utiliza la respiración tranquila ante retos.",
            "Muestra empatía cuando un compañero está triste y le ofrece un abrazo o dibujo.",
        ),
        4: (
            "Reconoce sus emociones en el termómetro del aula y mantiene buena disposición.",
            "Regula su entusiasmo durante los juegos motores siguiendo acuerdos previos.",
        ),
        3: (
            "Identifica su malestar con apoyo visual y acepta estrategias de calma guiada.",
            "Mostró timidez al inicio de la jornada pero se integró tras conversar.",
        ),
        2: (
            "Se frustró al cambiar de actividad; logró calmarse con acompañamiento breve.",
            "Manifestó llanto breve al despedirse en la entrada; requirió contención afectiva.",
        ),
        1: (
            "Presentó episodios reiterados de frustración intensa frente a límites del aula.",
            "Requirió contención emocional individual prolongada durante la jornada.",
        ),
    },
}

DECE_NOTES = (
    (
        "Se realiza observación directa en aula durante el juego libre y la transición a lectura.",
        "Coordinar acuerdos visuales diarios con docente titular.",
    ),
    (
        "Entrevista de seguimiento con representante para alinear rutinas de descanso y juego.",
        "Enviar guía breve de hábitos emocionales para reforzar en casa.",
    ),
    (
        "Se aplican estrategias de regulación sensorial y pausas activas en grupo pequeño.",
        "Evaluar evolución conductual en dos semanas junto a la docente.",
    ),
    (
        "Seguimiento telefónico con la familia; reportan avances positivos en espera de turnos.",
        "Mantener monitoreo quincenal en el rincón de emociones.",
    ),
    (
        "Revisión de antecedentes del periodo y observación durante actividad artística.",
        "Programar reunión de cierre o continuidad según progreso.",
    ),
)


def _table_counts(conn: psycopg.Connection) -> dict[str, int]:
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        ).fetchall()
    ]
    return {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in tables}


def _gen_phone(rng: random.Random) -> str:
    return f"09{rng.randint(80000000, 99999999)}"


def _gen_person_name(rng: random.Random, index: int) -> tuple[str, str]:
    pool = FIRST_NAMES_FEMALE if index % 2 == 0 else FIRST_NAMES_MALE
    first = pool[rng.randrange(len(pool))]
    second = pool[rng.randrange(len(pool))]
    if second == first:
        second = pool[(pool.index(first) + 3) % len(pool)]
    ap1 = LAST_NAMES_EC[rng.randrange(len(LAST_NAMES_EC))]
    ap2 = LAST_NAMES_EC[rng.randrange(len(LAST_NAMES_EC))]
    return f"{first} {second}", f"{ap1} {ap2}"


def _gen_unique_codes(rng: random.Random, count: int, existing: set[str]) -> list[str]:
    codes: list[str] = []
    while len(codes) < count:
        candidate = "".join(rng.choice(INVITATION_ALPHABET) for _ in range(8))
        if candidate not in existing:
            existing.add(candidate)
            codes.append(candidate)
    return codes


def _insert_aulas(conn: psycopg.Connection) -> tuple[list[int], list[int]]:
    active_ids: list[int] = []
    for nombre, nivel, curso, paralelo, cap in AULA_DEFS_ACTIVE:
        row = conn.execute(
            """
            INSERT INTO aulas (nombre, nivel, curso, paralelo, periodo_lectivo, capacidad, activa)
            VALUES (%s, %s, %s, %s, '2026-2027', %s, TRUE)
            RETURNING id
            """,
            (nombre, nivel, curso, paralelo, cap),
        ).fetchone()
        active_ids.append(int(row[0]))

    past_ids: list[int] = []
    for nombre, nivel, curso, paralelo, cap in AULA_DEFS_PAST:
        row = conn.execute(
            """
            INSERT INTO aulas (nombre, nivel, curso, paralelo, periodo_lectivo, capacidad, activa)
            VALUES (%s, %s, %s, %s, '2025-2026', %s, FALSE)
            RETURNING id
            """,
            (nombre, nivel, curso, paralelo, cap),
        ).fetchone()
        past_ids.append(int(row[0]))

    return active_ids, past_ids


def _insert_users_and_profiles(
    conn: psycopg.Connection, rng: random.Random, pw_hash: str
) -> dict[str, list[int]]:
    roles = {
        r[1]: int(r[0])
        for r in conn.execute("SELECT id, codigo FROM roles").fetchall()
    }
    now = datetime.now(UTC)
    docente_ids: list[int] = []
    dece_ids: list[int] = []
    rep_ids: list[int] = []

    # 32 docentes (index 0 = admin.demo, index 1 = admin2, 2..31 = docentes regulares)
    for i in range(32):
        nombres, apellidos = _gen_person_name(rng, i)
        correo = (
            SEED_MARKER_EMAIL
            if i == 0
            else f"docente.{i + 1:02d}@{SEED_EMAIL_DOMAIN}"
        )
        es_admin = i < 2
        ultimo_acceso = now - timedelta(hours=rng.randint(1, 240))
        u_row = conn.execute(
            """
            INSERT INTO usuarios
              (rol_id, correo, password_hash, nombres, apellidos, activo, ultimo_acceso)
            VALUES (%s, %s, %s, %s, %s, TRUE, %s)
            RETURNING id
            """,
            (roles["DOCENTE"], correo, pw_hash, nombres, apellidos, ultimo_acceso),
        ).fetchone()
        d_row = conn.execute(
            """
            INSERT INTO docentes
              (usuario_id, es_administrador, especialidad, telefono_contacto, activo)
            VALUES (%s, %s, %s, %s, TRUE)
            RETURNING id
            """,
            (
                int(u_row[0]),
                es_admin,
                SPECIALTIES[i % len(SPECIALTIES)],
                _gen_phone(rng),
            ),
        ).fetchone()
        docente_ids.append(int(d_row[0]))

    # 8 personal DECE
    for i in range(8):
        nombres, apellidos = _gen_person_name(rng, i + 100)
        correo = f"dece.{i + 1:02d}@{SEED_EMAIL_DOMAIN}"
        ultimo_acceso = now - timedelta(hours=rng.randint(1, 180))
        u_row = conn.execute(
            """
            INSERT INTO usuarios
              (rol_id, correo, password_hash, nombres, apellidos, activo, ultimo_acceso)
            VALUES (%s, %s, %s, %s, %s, TRUE, %s)
            RETURNING id
            """,
            (roles["DECE"], correo, pw_hash, nombres, apellidos, ultimo_acceso),
        ).fetchone()
        pd_row = conn.execute(
            """
            INSERT INTO personal_dece (usuario_id, cargo, activo)
            VALUES (%s, %s, TRUE)
            RETURNING id
            """,
            (int(u_row[0]), DECE_ROLES[i % len(DECE_ROLES)]),
        ).fetchone()
        dece_ids.append(int(pd_row[0]))

    # 560 representantes
    for i in range(560):
        nombres, apellidos = _gen_person_name(rng, i + 200)
        correo = f"familia.{i + 1:03d}@{SEED_EMAIL_DOMAIN}"
        ultimo_acceso = now - timedelta(days=rng.randint(0, 45))
        u_row = conn.execute(
            """
            INSERT INTO usuarios
              (rol_id, correo, password_hash, nombres, apellidos, activo, ultimo_acceso)
            VALUES (%s, %s, %s, %s, %s, TRUE, %s)
            RETURNING id
            """,
            (roles["REPRESENTANTE"], correo, pw_hash, nombres, apellidos, ultimo_acceso),
        ).fetchone()
        rep_row = conn.execute(
            """
            INSERT INTO representantes (usuario_id, telefono_contacto, activo)
            VALUES (%s, %s, TRUE)
            RETURNING id
            """,
            (int(u_row[0]), _gen_phone(rng)),
        ).fetchone()
        rep_ids.append(int(rep_row[0]))

    return {
        "docentes": docente_ids,
        "dece": dece_ids,
        "representantes": rep_ids,
    }


def _insert_asignaciones(
    conn: psycopg.Connection,
    existing_admin_docente_id: int | None,
    docente_ids: list[int],
    active_aulas: list[int],
    past_aulas: list[int],
) -> tuple[dict[int, list[int]], dict[int, list[int]]]:
    """Crea exactamente 60 asignaciones: 40 activas (2 por aula activa) y 20 pasadas."""
    active_map: dict[int, list[int]] = {aid: [] for aid in active_aulas}
    past_map: dict[int, list[int]] = {aid: [] for aid in past_aulas}
    used_pairs: set[tuple[int, int]] = set()
    inserted = 0

    # Si existe un docente real previo (ej. id=1), asignarle 2 aulas activas para que vea datos
    # en "Mi aula" sin alterar sus registros de usuarios/docentes.
    if existing_admin_docente_id is not None:
        for aula_id in active_aulas[:2]:
            conn.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, FALSE, '2026-09-01', TRUE)
                """,
                (existing_admin_docente_id, aula_id),
            )
            active_map[aula_id].append(existing_admin_docente_id)
            used_pairs.add((existing_admin_docente_id, aula_id))
            inserted += 1

    # 1 titular por cada una de las 20 aulas activas
    for idx, aula_id in enumerate(active_aulas):
        doc_id = docente_ids[idx % len(docente_ids)]
        conn.execute(
            """
            INSERT INTO asignaciones_docente
              (docente_id, aula_id, es_titular, fecha_asignacion, activo)
            VALUES (%s, %s, TRUE, '2026-09-01', TRUE)
            """,
            (doc_id, aula_id),
        )
        active_map[aula_id].append(doc_id)
        used_pairs.add((doc_id, aula_id))
        inserted += 1

    # Completar hasta 40 asignaciones activas (auxiliares / co-docentes)
    offset = 5
    aula_idx = 0
    while inserted < 40:
        aula_id = active_aulas[aula_idx % len(active_aulas)]
        doc_id = docente_ids[(aula_idx + offset) % len(docente_ids)]
        if (doc_id, aula_id) not in used_pairs:
            conn.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, FALSE, '2026-09-05', TRUE)
                """,
                (doc_id, aula_id),
            )
            active_map[aula_id].append(doc_id)
            used_pairs.add((doc_id, aula_id))
            inserted += 1
        else:
            offset += 1
        aula_idx += 1

    # 20 asignaciones pasadas inactivas en las 10 aulas 2025-2026
    for idx, aula_id in enumerate(past_aulas):
        for sub in range(2):
            doc_id = docente_ids[(idx * 2 + sub + 3) % len(docente_ids)]
            conn.execute(
                """
                INSERT INTO asignaciones_docente
                  (docente_id, aula_id, es_titular, fecha_asignacion, activo)
                VALUES (%s, %s, %s, '2025-09-01', FALSE)
                """,
                (doc_id, aula_id, sub == 0),
            )
            past_map[aula_id].append(doc_id)
            inserted += 1

    assert inserted == 60
    return active_map, past_map


def _insert_alumnos_and_matriculas(
    conn: psycopg.Connection,
    rng: random.Random,
    active_aulas: list[int],
    past_aulas: list[int],
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Crea 520 alumnos (500 activos, 20 inactivos) y 720 matrículas."""
    active_students: list[tuple[int, int]] = []
    past_student_aulas: list[tuple[int, int]] = []

    # 500 alumnos activos (25 por cada una de las 20 aulas activas)
    for i in range(500):
        nombres, apellidos = _gen_person_name(rng, i + 900)
        # Edades entre 3 y 6 años respecto a dic 2026
        birth_year = 2020 + (i % 4)
        birth_month = rng.randint(1, 12)
        birth_day = rng.randint(1, 28)
        fecha_nac = date(birth_year, birth_month, birth_day)
        avatar = AVATARS[i % len(AVATARS)]
        row = conn.execute(
            """
            INSERT INTO alumnos
              (nombres, apellidos, fecha_nacimiento, avatar_codigo,
               nivel_explorador, puntos_aventura, activo)
            VALUES (%s, %s, %s, %s, 1, 0, TRUE)
            RETURNING id
            """,
            (nombres, apellidos, fecha_nac, avatar),
        ).fetchone()
        alumno_id = int(row[0])
        aula_id = active_aulas[i // 25]
        # Usar procedimiento almacenado oficial con control de capacidad
        conn.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, aula_id))
        active_students.append((alumno_id, aula_id))

    # 200 matrículas históricas FINALIZADA en 2025-2026 para los primeros 200 alumnos
    for i in range(200):
        alumno_id = active_students[i][0]
        past_aula_id = past_aulas[i % len(past_aulas)]
        conn.execute(
            """
            INSERT INTO matriculas (alumno_id, aula_id, fecha_matricula, estado)
            VALUES (%s, %s, '2025-09-02', 'FINALIZADA')
            """,
            (alumno_id, past_aula_id),
        )
        past_student_aulas.append((alumno_id, past_aula_id))

    # 20 alumnos inactivos con matrícula RETIRADA en 2025-2026
    for i in range(20):
        nombres, apellidos = _gen_person_name(rng, i + 1500)
        fecha_nac = date(2020 + (i % 3), rng.randint(1, 12), rng.randint(1, 28))
        row = conn.execute(
            """
            INSERT INTO alumnos
              (nombres, apellidos, fecha_nacimiento, avatar_codigo,
               nivel_explorador, puntos_aventura, activo)
            VALUES (%s, %s, %s, %s, 1, 0, FALSE)
            RETURNING id
            """,
            (nombres, apellidos, fecha_nac, AVATARS[i % len(AVATARS)]),
        ).fetchone()
        alumno_id = int(row[0])
        past_aula_id = past_aulas[i % len(past_aulas)]
        conn.execute(
            """
            INSERT INTO matriculas (alumno_id, aula_id, fecha_matricula, estado)
            VALUES (%s, %s, '2025-09-02', 'RETIRADA')
            """,
            (alumno_id, past_aula_id),
        )

    return active_students, past_student_aulas


def _insert_codigos_and_vinculaciones(
    conn: psycopg.Connection,
    rng: random.Random,
    active_students: list[tuple[int, int]],
    rep_ids: list[int],
    active_doc_map: dict[int, list[int]],
) -> None:
    """Crea exactamente 700 códigos de invitación y 600 vinculaciones familiares."""
    existing_codes = {
        r[0] for r in conn.execute("SELECT codigo FROM codigos_invitacion").fetchall()
    }
    codes = _gen_unique_codes(rng, 700, existing_codes)
    now = datetime.now(UTC)

    # Construir 600 pares únicos (rep_id, alumno_id):
    # - Primeros 500: rep[i] -> active_students[i] (cubre los 500 alumnos activos)
    # - Siguientes 60: rep[500..559] -> active_students[0..59] (segundo representante del alumno)
    # - Últimos 40: rep[0..39] -> active_students[100..139] (segundo hijo para 40 representantes)
    pairs: list[tuple[int, int, int, str]] = []
    for i in range(500):
        al_id, au_id = active_students[i]
        pairs.append((rep_ids[i], al_id, au_id, "Madre" if i % 2 == 0 else "Padre"))
    for i in range(60):
        al_id, au_id = active_students[i]
        pairs.append((rep_ids[500 + i], al_id, au_id, "Padre" if i % 2 == 0 else "Madre"))
    for i in range(40):
        al_id, au_id = active_students[100 + i]
        pairs.append((rep_ids[i], al_id, au_id, PARENTESCOS[i % len(PARENTESCOS)]))

    assert len(pairs) == 600

    # 600 códigos USADO + 600 vinculaciones familiares
    for idx, (rep_id, al_id, au_id, parentesco) in enumerate(pairs):
        doc_id = active_doc_map[au_id][0]
        created_at = now - timedelta(days=rng.randint(15, 90))
        fecha_exp = created_at + timedelta(days=14)
        fecha_uso = created_at + timedelta(days=rng.randint(1, 5))
        c_row = conn.execute(
            """
            INSERT INTO codigos_invitacion
              (codigo, alumno_id, generado_por_docente_id, usado_por_representante_id,
               estado, fecha_expiracion, fecha_uso, created_at)
            VALUES (%s, %s, %s, %s, 'USADO', %s, %s, %s)
            RETURNING id
            """,
            (codes[idx], al_id, doc_id, rep_id, fecha_exp, fecha_uso, created_at),
        ).fetchone()
        conn.execute(
            """
            INSERT INTO vinculaciones_familiares
              (representante_id, alumno_id, codigo_invitacion_id,
               parentesco, activa, fecha_vinculacion)
            VALUES (%s, %s, %s, %s, TRUE, %s)
            """,
            (rep_id, al_id, int(c_row[0]), parentesco, fecha_uso),
        )

    # 60 códigos ACTIVO (expiración futura)
    for idx in range(60):
        al_id, au_id = active_students[(idx * 7) % len(active_students)]
        doc_id = active_doc_map[au_id][0]
        created_at = now - timedelta(days=rng.randint(1, 3))
        fecha_exp = now + timedelta(days=rng.randint(5, 20))
        conn.execute(
            """
            INSERT INTO codigos_invitacion
              (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion, created_at)
            VALUES (%s, %s, %s, 'ACTIVO', %s, %s)
            """,
            (codes[600 + idx], al_id, doc_id, fecha_exp, created_at),
        )

    # 25 códigos VENCIDO (created_at < fecha_expiracion < now)
    for idx in range(25):
        al_id, au_id = active_students[(idx * 11) % len(active_students)]
        doc_id = active_doc_map[au_id][0]
        created_at = now - timedelta(days=rng.randint(25, 60))
        fecha_exp = created_at + timedelta(days=7)
        conn.execute(
            """
            INSERT INTO codigos_invitacion
              (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion, created_at)
            VALUES (%s, %s, %s, 'VENCIDO', %s, %s)
            """,
            (codes[660 + idx], al_id, doc_id, fecha_exp, created_at),
        )

    # 15 códigos REVOCADO
    for idx in range(15):
        al_id, au_id = active_students[(idx * 13) % len(active_students)]
        doc_id = active_doc_map[au_id][0]
        created_at = now - timedelta(days=rng.randint(5, 15))
        fecha_exp = created_at + timedelta(days=14)
        conn.execute(
            """
            INSERT INTO codigos_invitacion
              (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion, created_at)
            VALUES (%s, %s, %s, 'REVOCADO', %s, %s)
            """,
            (codes[685 + idx], al_id, doc_id, fecha_exp, created_at),
        )


def _call_sp_conducta(
    conn: psycopg.Connection,
    alumno_id: int,
    aula_id: int,
    docente_id: int,
    categoria_id: int,
    puntaje: int,
    observacion: str,
    requiere_dece: bool,
    fecha_registro: datetime,
    sesion_id: Any = None,
) -> tuple[int, int | None]:
    row = conn.execute(
        """
        CALL sp_registrar_conducta_y_derivacion(
            %s::BIGINT, %s::BIGINT, %s::BIGINT, %s::SMALLINT, %s::SMALLINT,
            %s::VARCHAR, %s::BOOLEAN, %s::TIMESTAMPTZ,
            NULL::BIGINT, NULL::BIGINT, NULL::VARCHAR, FALSE::BOOLEAN, %s::UUID
        )
        """,
        (
            alumno_id,
            aula_id,
            docente_id,
            categoria_id,
            puntaje,
            observacion,
            requiere_dece,
            fecha_registro,
            sesion_id,
        ),
    ).fetchone()
    return int(row[0]), (int(row[1]) if row[1] is not None else None)


def _insert_conducta_y_dece(
    conn: psycopg.Connection,
    rng: random.Random,
    active_students: list[tuple[int, int]],
    past_student_aulas: list[tuple[int, int]],
    active_doc_map: dict[int, list[int]],
    past_doc_map: dict[int, list[int]],
    dece_ids: list[int],
) -> dict[int, list[int]]:
    """
    Crea exactamente:
      - 2,500 registros_conducta
      - 220 seguimientos_dece (60 PENDIENTE_REVISION, 110 EN_ACOMPANAMIENTO, 50 CERRADO)
      - 380 observaciones_dece
    Retorna los puntajes por alumno para correlacionar estados_conducta_aula.
    """
    now = datetime.now(UTC)
    scores_by_alumno: dict[int, list[int]] = {al_id: [] for al_id, _ in active_students}
    seguimiento_by_group: dict[str, list[int]] = {
        "pendiente": [],
        "acompanamiento": [],
        "cerrado": [],
    }
    total_reg = 0

    # 1. Alumnos 0..219 (220 alumnos con caso DECE) -> 4 registros cada uno = 880 registros
    for idx in range(220):
        al_id, au_id = active_students[idx]
        docs = active_doc_map[au_id]
        doc_titular = docs[0]
        doc_aux = docs[-1]

        # Registro 1: detonante DECE (hace 5..40 días)
        cat_trig = (idx % 3) + 1
        puntaje_trig = 1 if idx % 3 == 0 else 2
        obs_trig = OBS_BY_CATEGORY[cat_trig][puntaje_trig][idx % 2]
        fecha_trig = now - timedelta(days=rng.randint(5, 40), hours=rng.randint(1, 6))
        _, seg_id = _call_sp_conducta(
            conn, al_id, au_id, doc_titular, cat_trig, puntaje_trig, obs_trig, True, fecha_trig
        )
        assert seg_id is not None
        scores_by_alumno[al_id].append(puntaje_trig)
        total_reg += 1

        if idx < 60:
            seguimiento_by_group["pendiente"].append(seg_id)
        elif idx < 170:
            seguimiento_by_group["acompanamiento"].append(seg_id)
        else:
            seguimiento_by_group["cerrado"].append(seg_id)

        # Registros 2..4: evaluación integral de 3 categorías
        sesion_uuid = uuid4()
        fecha_int = now - timedelta(days=(0 if idx < 25 else rng.randint(1, 20)))
        for cat_id in (1, 2, 3):
            p = rng.choice((2, 3, 3, 4))
            obs = OBS_BY_CATEGORY[cat_id][p][(idx + cat_id) % 2]
            req_dece = idx < 120 and cat_id == 1 and p == 2
            _call_sp_conducta(
                conn, al_id, au_id, doc_aux, cat_id, p, obs, req_dece, fecha_int, sesion_uuid
            )
            scores_by_alumno[al_id].append(p)
            total_reg += 1

    # 2. Alumnos 220..499 (280 alumnos sin caso DECE) -> 5 registros cada uno = 1,400 registros
    for idx in range(220, 500):
        al_id, au_id = active_students[idx]
        docs = active_doc_map[au_id]
        doc_titular = docs[0]
        doc_aux = docs[-1]

        # 3 registros en sesión integral reciente
        sesion_uuid = uuid4()
        fecha_int = now - timedelta(days=(0 if idx < 250 else rng.randint(1, 60)))
        for cat_id in (1, 2, 3):
            p = rng.choice((3, 4, 4, 5, 5))
            obs = OBS_BY_CATEGORY[cat_id][p][(idx + cat_id) % 2]
            _call_sp_conducta(
                conn, al_id, au_id, doc_titular, cat_id, p, obs, False, fecha_int, sesion_uuid
            )
            scores_by_alumno[al_id].append(p)
            total_reg += 1

        # 2 registros individuales en meses previos
        for step in range(2):
            cat_id = ((idx + step) % 3) + 1
            p = rng.choice((3, 4, 5))
            obs = OBS_BY_CATEGORY[cat_id][p][(idx + step) % 2]
            fecha_prev = now - timedelta(days=rng.randint(65, 140), hours=rng.randint(1, 5))
            _call_sp_conducta(
                conn, al_id, au_id, doc_aux, cat_id, p, obs, False, fecha_prev
            )
            scores_by_alumno[al_id].append(p)
            total_reg += 1

    # 3. 220 registros históricos (2025-2026) en aulas pasadas = total 2,500
    for idx in range(200):
        al_id, past_au_id = past_student_aulas[idx]
        doc_id = past_doc_map[past_au_id][0]
        extra_count = 2 if idx < 20 else 1
        for rep in range(extra_count):
            cat_id = ((idx + rep) % 3) + 1
            p = rng.choice((3, 4, 5))
            obs = OBS_BY_CATEGORY[cat_id][p][rep % 2]
            fecha_hist = datetime(2025, 10, 15, 15, 0, tzinfo=UTC) + timedelta(
                days=(idx + rep * 20) % 180
            )
            _call_sp_conducta(conn, al_id, past_au_id, doc_id, cat_id, p, obs, False, fecha_hist)
            total_reg += 1

    assert total_reg == 2500

    # 4. Observaciones DECE (380 total):
    # - 0 en los 60 PENDIENTE_REVISION (quedan en PENDIENTE_REVISION)
    # - 280 en los 110 EN_ACOMPANAMIENTO (60 con 3 obs = 180, 50 con 2 obs = 100)
    #   El trigger trg_observacion_dece_auto_acompanamiento los pasa a EN_ACOMPANAMIENTO.
    obs_inserted = 0
    for idx, seg_id in enumerate(seguimiento_by_group["acompanamiento"]):
        count = 3 if idx < 60 else 2
        for n in range(count):
            dece_id = dece_ids[(idx + n) % len(dece_ids)]
            nota, paso = DECE_NOTES[(idx + n) % len(DECE_NOTES)]
            fecha_obs = now - timedelta(days=rng.randint(1, 18), hours=n)
            conn.execute(
                """
                INSERT INTO observaciones_dece
                  (seguimiento_id, personal_dece_id, nota_interna, proximo_paso, fecha_observacion)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (seg_id, dece_id, nota, paso, fecha_obs),
            )
            obs_inserted += 1

    # - 100 en los 50 casos que pasan a CERRADO (2 obs cada uno = 100)
    for idx, seg_id in enumerate(seguimiento_by_group["cerrado"]):
        for n in range(2):
            dece_id = dece_ids[(idx + n) % len(dece_ids)]
            nota, paso = DECE_NOTES[(idx + n + 2) % len(DECE_NOTES)]
            fecha_obs = now - timedelta(days=rng.randint(20, 35), hours=n)
            conn.execute(
                """
                INSERT INTO observaciones_dece
                  (seguimiento_id, personal_dece_id, nota_interna, proximo_paso, fecha_observacion)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (seg_id, dece_id, nota, paso, fecha_obs),
            )
            obs_inserted += 1
        conn.execute(
            "UPDATE seguimientos_dece SET estado = 'CERRADO' WHERE id = %s",
            (seg_id,),
        )

    assert obs_inserted == 380
    return scores_by_alumno


def _insert_estados_e_historial(
    conn: psycopg.Connection,
    rng: random.Random,
    active_students: list[tuple[int, int]],
    active_doc_map: dict[int, list[int]],
    scores_by_alumno: dict[int, list[int]],
) -> None:
    """Crea 500 estados_conducta_aula y 1,000 historial_estados_conducta_aula."""
    today = date.today()
    now = datetime.now(UTC)

    for idx, (al_id, au_id) in enumerate(active_students):
        docs = active_doc_map[au_id]
        doc1 = docs[0]
        doc2 = docs[-1]

        avg = sum(scores_by_alumno[al_id]) / max(1, len(scores_by_alumno[al_id]))
        if idx < 170:
            estado_final = "REQUIERE_APOYO" if avg < 2.6 else "EN_OBSERVACION"
        elif avg >= 4.4:
            estado_final = "DESTACADO"
        else:
            estado_final = "ADECUADO"

        estado_inicial = "EN_OBSERVACION" if idx < 170 else "ADECUADO"
        accion_final = "MANTENIDO" if idx % 3 == 0 else "ACTUALIZADO"
        if accion_final == "MANTENIDO":
            estado_final = estado_inicial

        fecha_rev = today if idx % 5 < 2 else (today - timedelta(days=rng.randint(1, 10)))
        fecha_cambio_1 = now - timedelta(days=rng.randint(25, 45))
        fecha_cambio_2 = datetime(
            fecha_rev.year, fecha_rev.month, fecha_rev.day, 15, 0, tzinfo=UTC
        )

        obs_estado = (
            "Seguimiento continuo en convivencia y autorregulación."
            if estado_final in {"EN_OBSERVACION", "REQUIERE_APOYO"}
            else "Desempeño positivo y constante en rutinas del aula."
        )

        conn.execute(
            """
            INSERT INTO historial_estados_conducta_aula
              (alumno_id, aula_id, docente_id, estado_anterior, estado_nuevo,
               tipo_accion, motivo, fecha_cambio)
            VALUES (%s, %s, %s, NULL, %s, 'ACTUALIZADO', %s, %s)
            """,
            (al_id, au_id, doc1, estado_inicial, "Evaluación inicial del periodo", fecha_cambio_1),
        )
        conn.execute(
            """
            INSERT INTO historial_estados_conducta_aula
              (alumno_id, aula_id, docente_id, estado_anterior, estado_nuevo,
               tipo_accion, motivo, fecha_cambio)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (al_id, au_id, doc2, estado_inicial, estado_final, accion_final, obs_estado, fecha_cambio_2),
        )
        conn.execute(
            """
            INSERT INTO estados_conducta_aula
              (alumno_id, aula_id, estado_actual, observacion_estado,
               actualizado_por_docente_id, ultimo_mantenido_por_docente_id,
               ultima_revision_jornada, ultimo_tipo_revision)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                al_id,
                au_id,
                estado_final,
                obs_estado,
                doc2 if accion_final == "ACTUALIZADO" else doc1,
                doc2 if accion_final == "MANTENIDO" else None,
                fecha_rev,
                accion_final,
            ),
        )


def _insert_infantil_progress(
    conn: psycopg.Connection,
    rng: random.Random,
    active_students: list[tuple[int, int]],
) -> None:
    """
    Crea exactamente:
      - 530 progreso_actividades_alumno
      - 430 resultados_juegos
      - 610 insignias_alumno (generadas automáticamente por triggers de PostgreSQL)
    """
    mision_ids = [
        int(r[0])
        for r in conn.execute(
            "SELECT id FROM actividades_educativas "
            "WHERE tipo = 'MISION_INFANTIL' AND activa = TRUE ORDER BY id ASC"
        ).fetchall()
    ]
    assert len(mision_ids) >= 3
    juego_row = conn.execute(
        "SELECT id FROM juegos WHERE codigo = 'BOSQUE_PAREJAS' LIMIT 1"
    ).fetchone()
    assert juego_row is not None
    juego_id = int(juego_row[0])

    today = date.today()
    now = datetime.now(UTC)

    # Grupo 1 (0..79): 3 misiones COMPLETADA + 2 juegos -> 240 prog, 160 juegos, 240 insignias
    # Grupo 2 (80..179): 1 COMPLETADA + 1 EN_PROGRESO + 1 juego -> 200 prog, 100 juegos, 200 insig.
    # Grupo 3 (180..249): 1 PENDIENTE + 1 juego -> 70 prog, 70 juegos, 70 insignias
    # Grupo 4 (250..349): 0 misiones + 1 juego -> 0 prog, 100 juegos, 100 insignias
    # Grupo 5 (350..369): 1 EN_PROGRESO + 0 juegos -> 20 prog, 0 juegos, 0 insignias
    for idx in range(370):
        al_id = active_students[idx][0]
        puntos = 0

        if idx < 80:
            for m_idx in range(3):
                conn.execute(
                    """
                    INSERT INTO progreso_actividades_alumno
                      (alumno_id, actividad_id, estado, fecha_asignacion)
                    VALUES (%s, %s, 'COMPLETADA', %s)
                    """,
                    (al_id, mision_ids[m_idx], today - timedelta(days=10 - m_idx)),
                )
                puntos += 15
            for g in range(2):
                pts = 15 if g == 0 else 10
                conn.execute(
                    """
                    INSERT INTO resultados_juegos
                      (alumno_id, juego_id, parejas_encontradas, intentos_totales,
                       estrellas, completado, puntos_otorgados, fecha_partida)
                    VALUES (%s, %s, 3, %s, %s, TRUE, %s, %s)
                    """,
                    (al_id, juego_id, rng.randint(4, 8), 3 - g, pts, now - timedelta(days=g + 1)),
                )
                puntos += pts
        elif idx < 180:
            conn.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'COMPLETADA', %s)
                """,
                (al_id, mision_ids[0], today - timedelta(days=5)),
            )
            conn.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'EN_PROGRESO', %s)
                """,
                (al_id, mision_ids[1], today - timedelta(days=1)),
            )
            puntos += 15
            pts = 10
            conn.execute(
                """
                INSERT INTO resultados_juegos
                  (alumno_id, juego_id, parejas_encontradas, intentos_totales,
                   estrellas, completado, puntos_otorgados, fecha_partida)
                VALUES (%s, %s, 3, %s, %s, TRUE, %s, %s)
                """,
                (al_id, juego_id, rng.randint(4, 9), rng.choice((2, 3)), pts, now - timedelta(days=2)),
            )
            puntos += pts
        elif idx < 250:
            conn.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'PENDIENTE', %s)
                """,
                (al_id, mision_ids[idx % 3], today),
            )
            pts = 10
            conn.execute(
                """
                INSERT INTO resultados_juegos
                  (alumno_id, juego_id, parejas_encontradas, intentos_totales,
                   estrellas, completado, puntos_otorgados, fecha_partida)
                VALUES (%s, %s, 3, %s, %s, TRUE, %s, %s)
                """,
                (al_id, juego_id, rng.randint(5, 10), rng.choice((2, 3)), pts, now - timedelta(days=3)),
            )
            puntos += pts
        elif idx < 350:
            pts = 10
            conn.execute(
                """
                INSERT INTO resultados_juegos
                  (alumno_id, juego_id, parejas_encontradas, intentos_totales,
                   estrellas, completado, puntos_otorgados, fecha_partida)
                VALUES (%s, %s, 3, %s, 3, TRUE, %s, %s)
                """,
                (al_id, juego_id, rng.randint(3, 6), pts, now - timedelta(days=4)),
            )
            puntos += pts
        else:
            conn.execute(
                """
                INSERT INTO progreso_actividades_alumno
                  (alumno_id, actividad_id, estado, fecha_asignacion)
                VALUES (%s, %s, 'EN_PROGRESO', %s)
                """,
                (al_id, mision_ids[idx % 3], today),
            )

        if puntos > 0:
            nivel = max(1, 1 + (puntos // 50))
            conn.execute(
                """
                UPDATE alumnos
                SET puntos_aventura = %s, nivel_explorador = %s
                WHERE id = %s
                """,
                (puntos, nivel, al_id),
            )


def run_seed() -> dict[str, int]:
    settings = get_settings()
    settings.validate_startup()
    rng = random.Random(20261217)
    pw_hash = hash_password(DEFAULT_TEST_PASSWORD, rounds=12)

    with psycopg.connect(build_conninfo(settings)) as conn, conn.transaction():
        already = conn.execute(
            "SELECT COUNT(*) FROM usuarios WHERE correo = %s",
            (SEED_MARKER_EMAIL,),
        ).fetchone()[0]
        if already > 0:
            print(
                "La población sintética ya existe en la base de datos "
                "(0 registros nuevos insertados para evitar duplicados)."
            )
            return {}

        before_counts = _table_counts(conn)

        existing_admin = conn.execute(
            """
            SELECT d.id FROM docentes d
            INNER JOIN usuarios u ON u.id = d.usuario_id
            WHERE d.es_administrador = TRUE AND d.activo = TRUE AND u.activo = TRUE
            ORDER BY d.id ASC LIMIT 1
            """
        ).fetchone()
        existing_admin_id = int(existing_admin[0]) if existing_admin else None

        active_aulas, past_aulas = _insert_aulas(conn)
        profiles = _insert_users_and_profiles(conn, rng, pw_hash)
        active_doc_map, past_doc_map = _insert_asignaciones(
            conn,
            existing_admin_id,
            profiles["docentes"],
            active_aulas,
            past_aulas,
        )
        active_students, past_student_aulas = _insert_alumnos_and_matriculas(
            conn, rng, active_aulas, past_aulas
        )
        _insert_codigos_and_vinculaciones(
            conn, rng, active_students, profiles["representantes"], active_doc_map
        )
        scores_by_alumno = _insert_conducta_y_dece(
            conn,
            rng,
            active_students,
            past_student_aulas,
            active_doc_map,
            past_doc_map,
            profiles["dece"],
        )
        _insert_estados_e_historial(
            conn, rng, active_students, active_doc_map, scores_by_alumno
        )
        _insert_infantil_progress(conn, rng, active_students)

        after_counts = _table_counts(conn)
        deltas = {
            table: after_counts[table] - before_counts[table]
            for table in sorted(after_counts)
            if after_counts[table] != before_counts[table]
        }
        total_new = sum(deltas.values())
        if total_new != TARGET_TOTAL_NEW_RECORDS:
            raise RuntimeError(
                f"Conteo total inesperado: {total_new} != {TARGET_TOTAL_NEW_RECORDS}. "
                f"Deltas: {deltas}"
            )

        print("Población sintética completada con éxito:")
        for table, delta in deltas.items():
            print(f"  - {table}: +{delta} (total={after_counts[table]})")
        print(f"TOTAL NUEVOS REGISTROS: {total_new}")
        return deltas


def main() -> None:
    run_seed()


if __name__ == "__main__":
    main()
