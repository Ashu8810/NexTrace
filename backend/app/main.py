import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings
from .database import create_readonly_engine
from .routes import account_intelligence, companies, health, knowledge_graph, trajectory, territories, leads, next_needs, pathfinder
from .services.pathfinder_service import EvaluationRuntime
from .middleware import PathfinderCors
from .routes import collection

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings if settings is not None else Settings.from_environment()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        engine = create_readonly_engine(configuration.database_path)
        application.state.engine = engine
        application.state.settings = configuration
        application.state.pathfinder_runtime = EvaluationRuntime()
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="NexTrace — Industrial Opportunity Intelligence",
        description="Company intelligence over SQLite, with local reviewed public-source collection into a separate live workspace.",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        PathfinderCors,
        allow_origins=list(configuration.cors_origins),
    )

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.error("Database request failed (%s)", type(exc).__name__)
        if request.url.path == "/api/health":
            return JSONResponse(
                status_code=503,
                content=health.HealthResponse(
                    status="degraded", database="unavailable", version=request.app.version
                ).model_dump(),
            )
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    application.include_router(health.router, prefix="/api")
    application.include_router(companies.router, prefix="/api")
    application.include_router(account_intelligence.router, prefix="/api")
    application.include_router(knowledge_graph.router, prefix="/api")
    application.include_router(trajectory.router, prefix="/api")
    application.include_router(territories.router, prefix="/api")
    application.include_router(leads.router, prefix="/api")
    application.include_router(next_needs.router, prefix="/api")
    application.include_router(pathfinder.router, prefix="/api")
    application.include_router(collection.router, prefix="/api")
    return application


app = create_app()
