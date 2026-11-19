from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

import app.db.models
from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.db.session import engine
from app.managers.mongo import mongo_manager
from app.managers.redis import redis_manager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await redis_manager.connect()
    await run_in_threadpool(mongo_manager.connect)
    yield
    await run_in_threadpool(mongo_manager.disconnect)
    await redis_manager.disconnect()
    await engine.dispose()

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )


    app.add_middleware(
        CORSMiddleware,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_v1_router)

    return app


app = create_app()