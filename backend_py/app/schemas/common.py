from typing import Any

from pydantic import BaseModel, ConfigDict


class ApiResponse(BaseModel):
    ok: bool = True
    message: str | None = None
    data: Any = None


def ok_response(data: Any = None, message: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"ok": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    return payload


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
