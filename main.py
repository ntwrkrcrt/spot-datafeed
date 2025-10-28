from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger

from api.health import router as health_router
from api.health import set_queue_manager as set_health_qm
from api.metrics import router as metrics_router
from api.metrics import set_queue_manager as set_metrics_qm
from middleware import (
    configure_cors_middleware,
    configure_exception_middleware,
    configure_monitoring_middleware,
)
from services.datafeed import MarketDatafeedService


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting app...")
    service = MarketDatafeedService()

    set_health_qm(service.queue_manager)
    set_metrics_qm(service.queue_manager)

    await service.start()
    logger.info("App started")

    yield

    logger.info("Shutting app...")
    await service.stop()
    logger.info("App stopped")


def _configure_middleware(app: FastAPI) -> None:
    configure_monitoring_middleware(app)
    configure_cors_middleware(app)
    configure_exception_middleware(app)


def _register_routes(app: FastAPI) -> None:
    app.include_router(health_router)
    app.include_router(metrics_router)


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=lifespan,
        title="Market datafeed service",
        description="",
        version="1.0.0",
    )

    _register_routes(app)
    _configure_middleware(app)

    return app


app = create_app()
