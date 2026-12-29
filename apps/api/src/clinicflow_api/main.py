from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from clinicflow_api.auth.routes import login_router, staff_router
from clinicflow_api.core.config import get_settings
from clinicflow_api.core.logging import configure_logging, get_logger
from clinicflow_api.schemas import HealthResponse

log = get_logger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    # The docs pages have no role check, so they exist in local development only (AD-7).
    docs_urls: dict[str, Any] = (
        {} if settings.env == "development" else {"openapi_url": None, "docs_url": None}
    )
    app = FastAPI(title="ClinicFlow API", version="0.0.0", **docs_urls)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok", service="clinicflow-api")

    # Feature routers are included here by stories.
    app.include_router(login_router)
    app.include_router(staff_router)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default also returns the rejected input, which may be a password or a patient
        # field, and which crashes the response when it is not valid Unicode.
        errors = [{key: e[key] for key in ("type", "loc", "msg")} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.exception_handler(Exception)
    async def unhandled(_request: Request, exc: Exception) -> JSONResponse:
        # Log the exception type only: messages may contain request data (patient fields).
        log.error("unhandled error", extra={"meta": {"error_type": type(exc).__name__}})
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


def app_factory() -> FastAPI:
    """Uvicorn entry point: `uvicorn clinicflow_api.main:app_factory --factory`."""
    configure_logging()
    return create_app()
