import asyncio
import sys

from app.core.config import get_settings
from app.core.database import close_pool, get_connection, open_pool


async def verify_database() -> None:
    settings = get_settings()
    settings.validate_startup()
    await open_pool(settings)
    try:
        async with get_connection() as conn:
            cur = await conn.execute(
                """
                SELECT COUNT(*) AS tables_count
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """
            )
            tables_count = (await cur.fetchone())["tables_count"]

            fn_cur = await conn.execute(
                """
                SELECT COUNT(*) AS fn_count
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'public'
                """
            )
            fn_count = (await fn_cur.fetchone())["fn_count"]

            trg_cur = await conn.execute(
                """
                SELECT COUNT(*) AS trg_count
                FROM pg_trigger
                WHERE NOT tgisinternal
                """
            )
            trg_count = (await trg_cur.fetchone())["trg_count"]

        print(
            f"PostgreSQL conectado OK | Tablas: {tables_count} | "
            f"Funciones/SP: {fn_count} | Triggers: {trg_count}"
        )
    finally:
        await close_pool()


def main() -> None:
    if sys.platform == "win32":
        asyncio.run(verify_database(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(verify_database())


if __name__ == "__main__":
    main()
