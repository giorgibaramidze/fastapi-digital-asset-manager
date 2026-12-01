import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

import app.db.models
from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.db.session import engine
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager
from app.managers.redis import redis_manager

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await redis_manager.connect()
    await run_in_threadpool(mongo_manager.connect)
    await run_in_threadpool(minio_manager.connect)
    logger.info("All managers connected (Redis, MongoDB, MinIO).")
    yield
    await run_in_threadpool(minio_manager.disconnect)
    await run_in_threadpool(mongo_manager.disconnect)
    await redis_manager.disconnect()
    await engine.dispose()
    logger.info("All managers disconnected.")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router)

    return app


app = create_app()
