import asyncio
import sys

import uvicorn

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    settings.validate_startup()

    config = uvicorn.Config(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=not settings.is_production,
    )
    server = uvicorn.Server(config)

    if sys.platform == "win32":
        asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(server.serve())


if __name__ == "__main__":
    main()
