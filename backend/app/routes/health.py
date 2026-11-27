from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from ..database import check_connectivity

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = "ok"
    database: Literal["connected", "unavailable"] = "connected"
    version: str


@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
def health(request: Request):
    check_connectivity(request.app.state.engine)
    return HealthResponse(version=request.app.version)
