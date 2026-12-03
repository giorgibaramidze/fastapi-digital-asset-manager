import asyncio
import os
from collections.abc import AsyncGenerator, Generator
from unittest.mock import MagicMock

os.environ.setdefault("SECRET_KEY", "test_secret_key_at_least_32_chars_long")

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

import app.db.models
from app.core.config import settings
from app.core.dependencies import get_redis
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.managers.dependencies import (
    get_minio_manager,
    get_mongo_manager,
)
from app.managers.minio import MinIOManager, minio_manager
from app.managers.mongo import MongoManager
from app.managers.redis import RedisManager
from app.tasks.assets import (
    bulk_delete_assets_task,
    delete_asset_task,
    upload_asset_task,
)
from app.tasks.email import send_verification_email_task

TEST_DB_NAME = f"{settings.POSTGRES_DB}_test"
TEST_DATABASE_URL = (
    make_url(settings.DATABASE_URL)
    .set(database=TEST_DB_NAME)
    .render_as_string(hide_password=False)
)
PG_CONNECT_ARGS = {"statement_cache_size": 0, "prepared_statement_cache_size": 0}


@pytest.fixture(scope="session")
def prepare_test_database() -> Generator[None, None, None]:
    async def _setup() -> None:
        admin_url = (
            make_url(settings.DATABASE_URL)
            .set(database="postgres")
            .render_as_string(hide_password=False)
        )
        admin_engine = create_async_engine(
            admin_url,
            isolation_level="AUTOCOMMIT",
            poolclass=NullPool,
            connect_args=PG_CONNECT_ARGS,
        )
        async with admin_engine.connect() as conn:
            exists = await conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DB_NAME},
            )
            if not exists:
                await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
        await admin_engine.dispose()

        test_engine = create_async_engine(
            TEST_DATABASE_URL, poolclass=NullPool, connect_args=PG_CONNECT_ARGS
        )
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        await test_engine.dispose()

    async def _teardown() -> None:
        test_engine = create_async_engine(
            TEST_DATABASE_URL, poolclass=NullPool, connect_args=PG_CONNECT_ARGS
        )
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()

    asyncio.run(_setup())
    yield
    asyncio.run(_teardown())


@pytest.fixture
async def db_session(
    prepare_test_database: None,
) -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(
        TEST_DATABASE_URL, poolclass=NullPool, connect_args=PG_CONNECT_ARGS
    )
    async with engine.connect() as conn:
        outer_tx = await conn.begin()
        session = AsyncSession(
            bind=conn,
            expire_on_commit=False,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await outer_tx.rollback()
    await engine.dispose()


@pytest.fixture
async def test_redis() -> AsyncGenerator[RedisManager, None]:
    manager = RedisManager(f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/15")
    await manager.connect()
    await manager._get_client().flushdb()
    yield manager
    await manager._get_client().flushdb()
    await manager.disconnect()


@pytest.fixture
def test_mongo() -> Generator[MongoManager, None, None]:
    test_db = f"{settings.MONGO_INITDB_DATABASE}_test"
    manager = MongoManager(settings.MONGO_URL, test_db)
    manager.connect()
    yield manager
    if manager._client:
        manager._client.drop_database(test_db)
    manager.disconnect()


@pytest.fixture
def test_minio() -> Generator[MinIOManager, None, None]:
    minio_manager.connect()
    yield minio_manager
    minio_manager.disconnect()


@pytest.fixture
async def client(
    db_session: AsyncSession,
    test_redis: RedisManager,
    test_mongo: MongoManager,
    test_minio: MinIOManager,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[AsyncClient, None]:
    for task in (
        send_verification_email_task,
        upload_asset_task,
        delete_asset_task,
        bulk_delete_assets_task,
    ):
        monkeypatch.setattr(task, "delay", MagicMock())

    app = create_app()

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        try:
            yield db_session
        except Exception:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_redis] = lambda: test_redis
    app.dependency_overrides[get_mongo_manager] = lambda: test_mongo
    app.dependency_overrides[get_minio_manager] = lambda: test_minio

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()