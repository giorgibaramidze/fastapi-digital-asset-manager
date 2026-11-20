from typing import Annotated

from fastapi import Depends

from app.managers.minio import MinIOManager, minio_manager
from app.managers.mongo import MongoManager, mongo_manager


def get_mongo_manager() -> MongoManager:
    """Return the shared MongoManager instance connected during lifespan."""
    return mongo_manager


def get_minio_manager() -> MinIOManager:
    """Return the shared MinIOManager instance connected during lifespan."""
    return minio_manager


MongoDep = Annotated[MongoManager, Depends(get_mongo_manager)]
MinIODep = Annotated[MinIOManager, Depends(get_minio_manager)]
