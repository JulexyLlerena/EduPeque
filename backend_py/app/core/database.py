from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import Settings, get_settings

_pool: AsyncConnectionPool | None = None


def build_conninfo(settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    sslmode = "require" if cfg.is_production else "prefer"
    return (
        f"host={cfg.db_host} "
        f"port={cfg.db_port} "
        f"dbname={cfg.db_name} "
        f"user={cfg.db_user} "
        f"password={cfg.db_password.get_secret_value()} "
        f"sslmode={sslmode}"
    )


async def open_pool(settings: Settings | None = None) -> AsyncConnectionPool:
    global _pool
    if _pool is None:
        cfg = settings or get_settings()
        cfg.validate_startup()
        _pool = AsyncConnectionPool(
            conninfo=build_conninfo(cfg),
            min_size=1,
            max_size=10,
            open=False,
            kwargs={"row_factory": dict_row},
        )
        await _pool.open()
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("El pool de conexiones PostgreSQL no ha sido inicializado.")
    return _pool


@asynccontextmanager
async def get_connection() -> AsyncIterator[AsyncConnection]:
    pool = get_pool()
    async with pool.connection() as conn:
        yield conn


@asynccontextmanager
async def transaction() -> AsyncIterator[AsyncConnection]:
    pool = get_pool()
    async with pool.connection() as conn, conn.transaction():
        yield conn


async def test_connection() -> bool:
    async with get_connection() as conn:
        cur = await conn.execute("SELECT 1 AS ok")
        row = await cur.fetchone()
        return bool(row and row.get("ok") == 1)
