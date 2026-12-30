from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import RequestResponseEndpoint

from clinicflow_api.appointments.routes import affected_router
from clinicflow_api.appointments.routes import router as appointments_router
from clinicflow_api.auth.routes import doctors_router, login_router, staff_router
from clinicflow_api.availability.routes import router as availability_router
from clinicflow_api.core.config import get_settings
from clinicflow_api.core.logging import configure_logging, error_meta, get_logger
from clinicflow_api.dashboard.routes import router as dashboard_router
from clinicflow_api.patients.routes import router as patients_router
from clinicflow_api.reminders.scheduler import scheduler_lifespan
from clinicflow_api.schemas import HealthResponse

log = get_logger(__name__)


def create_app(*, with_scheduler: bool = False) -> FastAPI:
    """Reminders are sent only `with_scheduler`, so that tests and the type export send none."""
    settings = get_settings()
    # The docs pages have no role check, so they exist in local development only (AD-7).
    docs_urls: dict[str, Any] = (
        {} if settings.env == "development" else {"openapi_url": None, "docs_url": None}
    )
    app = FastAPI(
        title="ClinicFlow API",
        version="0.0.0",
        lifespan=scheduler_lifespan if with_scheduler else None,
        **docs_urls,
    )

    @app.middleware("http")
    async def unhandled_errors(request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Caught here, not in an exception handler: after a handler for Exception, Starlette raises
        # the error again and the server logs its message, which may hold patient fields (INV-7).
        try:
            return await call_next(request)
        except Exception as exc:
            # The first frame is this middleware itself.
            meta = error_meta(exc, skip_frames=1)
            log.error("unhandled error", extra={"meta": meta})
            return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    # Added last, so it is the outer layer and error responses get CORS headers too.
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
    app.include_router(doctors_router)
    app.include_router(availability_router)
    app.include_router(patients_router)
    app.include_router(appointments_router)
    app.include_router(affected_router)
    app.include_router(dashboard_router)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default also returns the rejected input, which may be a password or a patient
        # field, and which crashes the response when it is not valid Unicode.
        errors = [{key: e[key] for key in ("type", "loc", "msg")} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    return app


def app_factory() -> FastAPI:
    """Uvicorn entry point: `uvicorn clinicflow_api.main:app_factory --factory`."""
    configure_logging()
    return create_app(with_scheduler=True)
