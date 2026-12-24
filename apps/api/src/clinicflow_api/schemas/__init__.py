"""Pydantic request/response schemas (the API contract exported to OpenAPI)."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
