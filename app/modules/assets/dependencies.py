from typing import Annotated

from fastapi import Depends

from app.managers.dependencies import MinIODep, MongoDep
from app.modules.assets.service import AssetService
from app.modules.auth.dependencies import RedisDep
from app.modules.projects.dependencies import ProjectRepoDep


def get_asset_service(
    project_repo: ProjectRepoDep,
    redis: RedisDep,
    mongo: MongoDep,
    minio: MinIODep,
) -> AssetService:
    """Provide AssetService wired with repository and external managers."""
    return AssetService(
        project_repo=project_repo,
        redis=redis,
        mongo=mongo,
        minio=minio,
    )
AssetServiceDep = Annotated[AssetService, Depends(get_asset_service)]