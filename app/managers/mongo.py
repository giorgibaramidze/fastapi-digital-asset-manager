from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.core.config import settings
from app.core.enums import AssetType


class MongoManager:
    """Thin sync wrapper around a PyMongo connection pool."""

    def __init__(self, mongo_url: str, db_name: str) -> None:
        """Store Mongo connection settings; call connect() before queries."""
        self._mongo_url = mongo_url
        self._db_name = db_name
        self._client: MongoClient[dict[str, Any]] | None = None
        self._db: Database[dict[str, Any]] | None = None

    def connect(self) -> None:
        """Open the Mongo client and ping so startup fails fast."""
        if not self._client:
            client: MongoClient[dict[str, Any]] = MongoClient(self._mongo_url)
            client.admin.command("ping")
            self._client = client
            self._db = client[self._db_name]

    def disconnect(self) -> None:
        """Close the underlying PyMongo client."""
        if self._client:
            self._client.close()
            self._client = None
            self._db = None

    def _get_db(self) -> Database[dict[str, Any]]:
        if self._db is None:
            raise RuntimeError("MongoManager is not connected. Call connect() first.")
        return self._db

    def _collection(self, asset_type: AssetType) -> Collection[dict[str, Any]]:
        """Return the Mongo collection for the given asset type."""
        return self._get_db()[asset_type.value]

    def insert(
        self,
        asset_type: AssetType,
        document: dict[str, Any],
    ) -> dict[str, Any]:
        """Insert an asset metadata document and return it without Mongo's _id."""
        doc_copy = dict(document)
        self._collection(asset_type).insert_one(doc_copy)
        doc_copy.pop("_id", None)
        return doc_copy

    def get(
        self,
        asset_type: AssetType,
        asset_id: int,
    ) -> dict[str, Any] | None:
        """Fetch a single asset metadata document by asset_id."""
        return self._collection(asset_type).find_one(
            {"asset_id": asset_id},
            {"_id": 0},
        )

    def exists(self, asset_type: AssetType, asset_id: int) -> bool:
        """Return True if an asset document exists in the given collection."""
        return (
            self._collection(asset_type).count_documents(
                {"asset_id": asset_id},
                limit=1,
            )
            > 0
        )

    def list_by_filter(
        self,
        asset_type: AssetType,
        filters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """List all asset documents matching the filter dictionary."""
        return list(self._collection(asset_type).find(filters, {"_id": 0}))

    def delete(self, asset_type: AssetType, asset_id: int) -> bool:
        """Delete a single asset document; returns True if deleted."""
        result = self._collection(asset_type).delete_one({"asset_id": asset_id})
        return result.deleted_count > 0

    def delete_many(
        self,
        asset_type: AssetType,
        filters: dict[str, Any],
    ) -> int:
        """Delete all asset documents matching filters."""
        result = self._collection(asset_type).delete_many(filters)
        return result.deleted_count


mongo_manager = MongoManager(settings.MONGO_URL, settings.MONGO_INITDB_DATABASE)
