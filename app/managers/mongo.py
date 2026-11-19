from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.enums import AssetType


class MongoManager:
    """Thin async wrapper around a PyMongo connection pool."""

    def __init__(self, mongo_url: str, db_name: str) -> None:
        """Store Mongo connection settings; call connect() before queries."""
        self._mongo_url = mongo_url
        self._db_name = db_name
        self._client: AsyncMongoClient[dict[str, Any]] | None = None
        self._db: AsyncDatabase[dict[str, Any]] | None = None

    def connect(self) -> None:
        """Open the async Mongo client and ping so startup fails fast."""
        if not self._client:
            client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(self._mongo_url)
            client.admin.command("ping")
            self._client = client
            self._db = client[self._db_name]

    async def disconnect(self) -> None:
        """Close the underlying async PyMongo client."""
        if self._client:
            await self._client.close()
            self._client = None
            self._db = None

    def _get_db(self) -> AsyncDatabase[dict[str, Any]]:
        if self._db is None:
            raise RuntimeError("MongoManager is not connected. Call connect() first.")
        return self._db

    def _collection(self, asset_type: AssetType) -> AsyncCollection[dict[str, Any]]:
        """Return the async Mongo collection for the given asset type."""
        return self._get_db()[asset_type.value]


mongo_manager = MongoManager(settings.MONGO_URL, settings.MONGO_INITDB_DATABASE)