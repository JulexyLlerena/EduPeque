from datetime import datetime
from typing import Any

from app.core.database import get_connection


async def find_user_by_email_with_profiles(correo: str) -> dict[str, Any] | None:
    sql = """
        SELECT u.id, u.correo, u.password_hash, u.nombres, u.apellidos, u.activo,
               r.codigo AS rol,
               d.id AS docente_id, d.es_administrador, d.especialidad, d.activo AS docente_activo,
               pd.id AS personal_dece_id, pd.cargo AS dece_cargo, pd.activo AS dece_activo,
               rep.id AS representante_id, rep.activo AS representante_activo
        FROM usuarios u
        INNER JOIN roles r ON r.id = u.rol_id
        LEFT JOIN docentes d ON d.usuario_id = u.id
        LEFT JOIN personal_dece pd ON pd.usuario_id = u.id
        LEFT JOIN representantes rep ON rep.usuario_id = u.id
        WHERE LOWER(u.correo) = LOWER(%s)
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (correo,))
        return await cur.fetchone()


async def find_user_by_id_with_profiles(usuario_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT u.id, u.correo, u.nombres, u.apellidos, u.activo,
               r.codigo AS rol,
               d.id AS docente_id, d.es_administrador, d.especialidad, d.activo AS docente_activo,
               pd.id AS personal_dece_id, pd.cargo AS dece_cargo, pd.activo AS dece_activo,
               rep.id AS representante_id, rep.activo AS representante_activo
        FROM usuarios u
        INNER JOIN roles r ON r.id = u.rol_id
        LEFT JOIN docentes d ON d.usuario_id = u.id
        LEFT JOIN personal_dece pd ON pd.usuario_id = u.id
        LEFT JOIN representantes rep ON rep.usuario_id = u.id
        WHERE u.id = %s
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (usuario_id,))
        return await cur.fetchone()


async def update_last_access(usuario_id: int) -> None:
    async with get_connection() as conn:
        await conn.execute("UPDATE usuarios SET ultimo_acceso = NOW() WHERE id = %s", (usuario_id,))


async def create_session(sid: str, sess_json: str, expire_at: datetime) -> None:
    sql = """
        INSERT INTO sessions (sid, sess, expire)
        VALUES (%s, %s::json, %s)
        ON CONFLICT (sid) DO UPDATE SET
            sess = EXCLUDED.sess,
            expire = EXCLUDED.expire
    """
    async with get_connection() as conn:
        await conn.execute(sql, (sid, sess_json, expire_at))


async def get_active_session(sid: str) -> dict[str, Any] | None:
    sql = """
        SELECT sid, sess, expire
        FROM sessions
        WHERE sid = %s AND expire > NOW()
        LIMIT 1
    """
    async with get_connection() as conn:
        cur = await conn.execute(sql, (sid,))
        return await cur.fetchone()


async def touch_session(sid: str, ttl_seconds: int) -> None:
    sql = """
        UPDATE sessions
        SET expire = NOW() + make_interval(secs => %s)
        WHERE sid = %s
    """
    async with get_connection() as conn:
        await conn.execute(sql, (ttl_seconds, sid))


async def delete_session(sid: str) -> None:
    async with get_connection() as conn:
        await conn.execute("DELETE FROM sessions WHERE sid = %s", (sid,))


async def purge_expired_sessions() -> None:
    async with get_connection() as conn:
        await conn.execute("DELETE FROM sessions WHERE expire <= NOW()")
