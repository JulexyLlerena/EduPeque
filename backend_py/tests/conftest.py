import asyncio
import sys
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.rate_limit import code_validation_rate_limiter, login_rate_limiter


def make_test_client(app: FastAPI) -> TestClient:
    if sys.platform == "win32":
        return TestClient(
            app,
            backend="asyncio",
            backend_options={"loop_factory": asyncio.SelectorEventLoop},
        )
    return TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> Iterator[None]:
    login_rate_limiter.reset()
    code_validation_rate_limiter.reset()
    yield
    login_rate_limiter.reset()
    code_validation_rate_limiter.reset()
