import random
import unicodedata
from datetime import UTC, date, datetime, timedelta

import psycopg

from app.core.config import get_settings
from app.core.database import build_conninfo
from app.core.security import hash_password

PROVINCIAS_CIUDAD = [
    ("12", "Quevedo"),
    ("17", "Quito"),
    ("09", "Guayaquil"),
    ("01", "Cuenca"),
    ("13", "Manta"),
    ("18", "Ambato"),
    ("06", "Riobamba"),
    ("11", "Loja"),
    ("23", "Santo Domingo"),
    ("07", "Machala"),
]

FIRST_NAMES_FEMALE = (
    "Sofía", "Valentina", "Isabella", "Camila", "Lucía", "Victoria", "Martina",
    "Antonella", "Emilia", "Samantha", "Gabriela", "Doménica", "Salomé", "Paula",
    "Daniela", "Valeria", "Renata", "Ariana", "Andrea", "Natalia", "Carolina",
    "Fernanda", "Mía", "Zoe", "Elena", "Adriana", "Mariana", "Juliana", "Sara", "Ana",
    "Scarlet", "Amelia", "Rafaela", "Maite", "Bianca",
)

FIRST_NAMES_MALE = (
    "Mateo", "Sebastián", "Emiliano", "Nicolás", "Thiago", "Samuel", "Alejandro",
    "Joaquín", "Gabriel", "Martín", "Lucas", "Tomás", "Andrés", "Diego", "Julián",
    "Benjamín", "Adrián", "Daniel", "Felipe", "Esteban", "Leonardo", "Cristian",
    "Matías", "David", "Isaac", "Josué", "Fernando", "Eduardo", "Carlos", "Pablo",
    "Damián", "Gael", "Liam", "Bruno",
)

LAST_NAMES_EC = (
    "Mendoza", "Torres", "Salazar", "Morales", "Paredes", "Cedeño", "Zambrano",
    "Vásquez", "Herrera", "Andrade", "Castillo", "Quintero", "Benítez", "Espinosa",
    "Córdova", "Jaramillo", "Villavicencio", "Alvarado", "Naranjo", "Pacheco",
    "Galarza", "Reyes", "Ortiz", "Guerrero", "Molina", "Calderón", "Chávez",
    "Montoya", "Cabrera", "Proaño", "Maldonado", "Carrión", "Sánchez", "Ramos",
    "Ponce", "Vera", "Mera", "Loor", "Acosta", "Brito", "Cárdenas", "Delgado",
    "Macías", "Intriago", "Basurto", "Velasco", "Salinas", "Cevallos",
)

AVATARS = ("menta", "violeta", "sol", "coral", "melocoton", "lila", "cielo")
INVITATION_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _strip_accents(value: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", value) if unicodedata.category(ch) != "Mn"
    ).lower()


FEMALE_SET = {_strip_accents(n) for n in FIRST_NAMES_FEMALE}
MALE_SET = {_strip_accents(n) for n in FIRST_NAMES_MALE}


def compute_ec_cedula(prov_code: str, third_digit: int, seq6: int) -> str:
    base9 = f"{prov_code}{third_digit}{seq6:06d}"
    total = 0
    for idx, ch in enumerate(base9):
        digit = int(ch)
        if idx % 2 == 0:
            digit *= 2
            if digit >= 10:
                digit -= 9
        total += digit
    check = (10 - (total % 10)) % 10
    return f"{base9}{check}"


def next_unique_cedula(
    used: set[str], seed: int, is_user: bool = False
) -> tuple[str, str]:
    idx = seed % len(PROVINCIAS_CIUDAD)
    prov, ciudad = PROVINCIAS_CIUDAD[idx]
    offset = seed
    while True:
        third = 5 if is_user else ((offset // 900000) % 5)
        seq6 = (10000 + offset) % 1_000_000
        candidate = compute_ec_cedula(prov, third, seq6)
        if candidate not in used:
            used.add(candidate)
            return candidate, ciudad
        offset += 1007


def main() -> None:
    settings = get_settings()
    conninfo = build_conninfo(settings)
    rng = random.Random(20261217)

    with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE aulas
            SET nivel = CASE
                  WHEN curso ILIKE '%Preparatoria%' OR curso ILIKE '%EGB%'
                    THEN 'Educación General Básica'
                  ELSE 'Educación Inicial'
                END,
                curso = CASE
                  WHEN curso ILIKE '%Preparatoria%' OR curso ILIKE '%EGB%'
                    THEN '1.º EGB (Preparatoria)'
                  WHEN curso ILIKE '%Inicial 1%' THEN 'Inicial 1'
                  WHEN curso ILIKE '%Inicial 2%' THEN 'Inicial 2'
                  ELSE curso
                END
            """
        )
        cur.execute(
            """
            UPDATE aulas SET nombre = '103'
            WHERE id = 201 AND nombre = '501'
              AND NOT EXISTS (
                SELECT 1 FROM aulas x
                WHERE x.nombre = '103'
                  AND x.periodo_lectivo = aulas.periodo_lectivo
                  AND x.id <> 201
              )
            """
        )
        cur.execute(
            """
            UPDATE aulas SET nombre = '205'
            WHERE id = 209 AND nombre = '502'
              AND NOT EXISTS (
                SELECT 1 FROM aulas x
                WHERE x.nombre = '205'
                  AND x.periodo_lectivo = aulas.periodo_lectivo
                  AND x.id <> 209
              )
            """
        )
        cur.execute(
            """
            UPDATE aulas SET nombre = '103'
            WHERE id = 221 AND nombre = '501'
              AND NOT EXISTS (
                SELECT 1 FROM aulas x
                WHERE x.nombre = '103'
                  AND x.periodo_lectivo = aulas.periodo_lectivo
                  AND x.id <> 221
              )
            """
        )

        cur.execute("UPDATE aulas SET capacidad = 28 WHERE id = 1 AND COALESCE(capacidad, 0) < 28")
        cur.execute("UPDATE aulas SET capacidad = 30 WHERE id = 2 AND COALESCE(capacidad, 0) < 30")

        cur.execute("SELECT id, nombres, genero, ciudad FROM alumnos ORDER BY id")
        all_alumnos = cur.fetchall()
        completed_genero = 0
        completed_ciudad = 0
        for al_id, nombres, genero, ciudad in all_alumnos:
            updates: dict[str, str] = {}
            if not genero or not str(genero).strip():
                first = _strip_accents(str(nombres).strip().split()[0])
                if first in FEMALE_SET:
                    updates["genero"] = "Femenino"
                elif first in MALE_SET:
                    updates["genero"] = "Masculino"
            if not ciudad or not str(ciudad).strip():
                updates["ciudad"] = PROVINCIAS_CIUDAD[al_id % len(PROVINCIAS_CIUDAD)][1]
            if updates:
                if "genero" in updates:
                    completed_genero += 1
                if "ciudad" in updates:
                    completed_ciudad += 1
                cur.execute(
                    """
                    UPDATE alumnos
                    SET genero = COALESCE(%s, genero),
                        ciudad = COALESCE(%s, ciudad)
                    WHERE id = %s
                    """,
                    (updates.get("genero"), updates.get("ciudad"), al_id),
                )

        cur.execute(
            "SELECT TRIM(cedula) FROM alumnos WHERE cedula IS NOT NULL AND TRIM(cedula) <> ''"
        )
        used_cedulas = {r[0] for r in cur.fetchall()}
        cur.execute(
            "SELECT TRIM(cedula) FROM usuarios WHERE cedula IS NOT NULL AND TRIM(cedula) <> ''"
        )
        used_cedulas |= {r[0] for r in cur.fetchall()}

        cur.execute("SELECT COUNT(*) FROM alumnos")
        before_total_alumnos = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM alumnos WHERE activo = TRUE")
        before_active_alumnos = int(cur.fetchone()[0])

        cur.execute(
            """
            SELECT a.id, a.nombre, a.curso, a.paralelo, a.capacidad,
                   COUNT(DISTINCT CASE
                     WHEN m.estado = 'ACTIVA' AND al.activo = TRUE THEN m.alumno_id
                   END) AS actuales
            FROM aulas a
            LEFT JOIN matriculas m ON m.aula_id = a.id
            LEFT JOIN alumnos al ON al.id = m.alumno_id
            WHERE a.activa = TRUE AND a.periodo_lectivo = '2026-2027'
            GROUP BY a.id, a.nombre, a.curso, a.paralelo, a.capacidad
            ORDER BY a.curso, a.paralelo, a.id
            """
        )
        active_aulas = cur.fetchall()

        cur.execute(
            """
            SELECT aula_id, docente_id
            FROM asignaciones_docente
            WHERE activo = TRUE
            ORDER BY es_titular DESC, id ASC
            """
        )
        doc_by_aula: dict[int, int] = {}
        for au_id, d_id in cur.fetchall():
            doc_by_aula.setdefault(int(au_id), int(d_id))

        cur.execute("SELECT codigo FROM codigos_invitacion")
        used_codes = {r[0] for r in cur.fetchall()}

        cur.execute("SELECT id FROM roles WHERE codigo = 'REPRESENTANTE' LIMIT 1")
        rep_rol_id = int(cur.fetchone()[0])
        cur.execute("SELECT COALESCE(MAX(id), 0) FROM alumnos")
        seed_seq = int(cur.fetchone()[0]) + 100
        cur.execute("SELECT COALESCE(MAX(id), 0) FROM usuarios")
        user_seed_seq = int(cur.fetchone()[0]) + 100

        pw_hash = hash_password("EduPeque#2026", rounds=4)
        now = datetime.now(UTC)

        created_students: list[tuple[int, int, str]] = []
        for au_id, au_nombre, curso, _paralelo, cap, actuales in active_aulas:
            if curso == "Inicial 1":
                target = 26 if au_nombre == "303" else 28
                birth_year = 2023
            elif curso == "Inicial 2":
                target = 28
                birth_year = 2022
            else:
                target = 30
                birth_year = 2021

            if cap is not None:
                target = min(target, int(cap))

            to_add = max(0, target - int(actuales))
            for idx in range(to_add):
                seed_seq += 1
                is_female = (seed_seq % 2) == 0
                pool = FIRST_NAMES_FEMALE if is_female else FIRST_NAMES_MALE
                n1 = rng.choice(pool)
                n2 = rng.choice(pool)
                if n2 == n1:
                    n2 = pool[(pool.index(n1) + 5) % len(pool)]
                ap1 = rng.choice(LAST_NAMES_EC)
                ap2 = rng.choice(LAST_NAMES_EC)
                nombres = f"{n1} {n2}"
                apellidos = f"{ap1} {ap2}"
                genero = "Femenino" if is_female else "Masculino"
                cedula, ciudad = next_unique_cedula(used_cedulas, seed_seq, is_user=False)
                fecha_nac = date(birth_year, rng.randint(1, 12), rng.randint(1, 28))
                avatar = AVATARS[(seed_seq + idx) % len(AVATARS)]

                cur.execute(
                    """
                    INSERT INTO alumnos
                      (nombres, apellidos, cedula, genero, ciudad, fecha_nacimiento,
                       avatar_codigo, nivel_explorador, puntos_aventura, activo)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 1, 0, TRUE)
                    RETURNING id
                    """,
                    (nombres, apellidos, cedula, genero, ciudad, fecha_nac, avatar),
                )
                alumno_id = int(cur.fetchone()[0])
                cur.execute("CALL sp_matricular_alumno_seguro(%s, %s, NULL)", (alumno_id, au_id))
                created_students.append((alumno_id, int(au_id), apellidos))

        for idx, (al_id, au_id, apellidos) in enumerate(created_students):
            doc_id = doc_by_aula.get(au_id, 1)
            if idx % 5 != 0:
                user_seed_seq += 1
                is_f = idx % 2 == 0
                pool = FIRST_NAMES_FEMALE if is_f else FIRST_NAMES_MALE
                r_nom = f"{rng.choice(pool)} {rng.choice(pool)}"
                r_ap = f"{apellidos.split()[0]} {rng.choice(LAST_NAMES_EC)}"
                r_ced, _ = next_unique_cedula(used_cedulas, user_seed_seq, is_user=True)
                r_mail = f"familia.ec.{al_id}@demo.edupeque.ec"
                r_tel = f"09{rng.randint(80000000, 99999999)}"
                cur.execute(
                    """
                    INSERT INTO usuarios
                      (rol_id, correo, password_hash, nombres, apellidos, cedula, activo)
                    VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                    ON CONFLICT (correo) DO UPDATE SET cedula = EXCLUDED.cedula
                    RETURNING id
                    """,
                    (rep_rol_id, r_mail, pw_hash, r_nom, r_ap, r_ced),
                )
                u_id = int(cur.fetchone()[0])
                cur.execute(
                    """
                    INSERT INTO representantes (usuario_id, telefono_contacto, activo)
                    VALUES (%s, %s, TRUE)
                    ON CONFLICT (usuario_id) DO UPDATE SET activo = TRUE
                    RETURNING id
                    """,
                    (u_id, r_tel),
                )
                rep_id = int(cur.fetchone()[0])
                while True:
                    code = "".join(rng.choice(INVITATION_ALPHABET) for _ in range(8))
                    if code not in used_codes:
                        used_codes.add(code)
                        break
                created_at = now - timedelta(days=rng.randint(4, 20))
                exp_at = created_at + timedelta(days=14)
                used_at = created_at + timedelta(days=1)
                cur.execute(
                    """
                    INSERT INTO codigos_invitacion
                      (codigo, alumno_id, generado_por_docente_id, usado_por_representante_id,
                       estado, fecha_expiracion, fecha_uso, created_at)
                    VALUES (%s, %s, %s, %s, 'USADO', %s, %s, %s)
                    RETURNING id
                    """,
                    (code, al_id, doc_id, rep_id, exp_at, used_at, created_at),
                )
                cod_id = int(cur.fetchone()[0])
                cur.execute(
                    """
                    INSERT INTO vinculaciones_familiares
                      (representante_id, alumno_id, codigo_invitacion_id,
                       parentesco, activa, fecha_vinculacion)
                    VALUES (%s, %s, %s, %s, TRUE, %s)
                    ON CONFLICT (representante_id, alumno_id) DO NOTHING
                    """,
                    (rep_id, al_id, cod_id, "Madre" if is_f else "Padre", used_at),
                )
            else:
                while True:
                    code = "".join(rng.choice(INVITATION_ALPHABET) for _ in range(8))
                    if code not in used_codes:
                        used_codes.add(code)
                        break
                cur.execute(
                    """
                    INSERT INTO codigos_invitacion
                      (codigo, alumno_id, generado_por_docente_id, estado, fecha_expiracion)
                    VALUES (%s, %s, %s, 'ACTIVO', %s)
                    """,
                    (code, al_id, doc_id, now + timedelta(days=14)),
                )

            cat_id = (idx % 3) + 1
            puntaje = rng.choice((3, 4, 4, 5))
            obs_map = {
                1: "Participa con respeto en actividades grupales y espera su turno.",
                2: "Organiza sus materiales escolares con autonomía al terminar la jornada.",
                3: "Expresa sus emociones con calma y colabora con sus compañeros.",
            }
            cur.execute(
                """
                CALL sp_registrar_conducta_y_derivacion(
                    %s::BIGINT, %s::BIGINT, %s::BIGINT, %s::SMALLINT, %s::SMALLINT,
                    %s::VARCHAR, FALSE::BOOLEAN, %s::TIMESTAMPTZ,
                    NULL::BIGINT, NULL::BIGINT, NULL::VARCHAR, FALSE::BOOLEAN, NULL::UUID
                )
                """,
                (
                    al_id,
                    au_id,
                    doc_id,
                    cat_id,
                    puntaje,
                    obs_map[cat_id],
                    now - timedelta(days=rng.randint(1, 15)),
                ),
            )

        conn.commit()

        cur.execute("SELECT COUNT(*) FROM alumnos")
        after_total_alumnos = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM alumnos WHERE activo = TRUE")
        after_active_alumnos = int(cur.fetchone()[0])
        cur.execute(
            """
            SELECT COUNT(*) FROM alumnos
            WHERE cedula IS NULL OR TRIM(cedula) = ''
               OR genero IS NULL OR TRIM(genero) = ''
               OR ciudad IS NULL OR TRIM(ciudad) = ''
            """
        )
        pending_alumnos = int(cur.fetchone()[0])

        print(f"Completados genero (antiguos): {completed_genero}, ciudad: {completed_ciudad}")
        print(f"Alumnos antes: {before_total_alumnos} (activos: {before_active_alumnos})")
        print(
            f"Alumnos despues: {after_total_alumnos} (activos: {after_active_alumnos}), "
            f"nuevos: {len(created_students)}"
        )
        print(f"Alumnos con algun campo pendiente: {pending_alumnos}")


if __name__ == "__main__":
    main()
