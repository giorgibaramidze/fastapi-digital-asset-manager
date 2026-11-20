from typing import Annotated

from fastapi import Depends

from app.modules.assets.service import AssetService
from app.modules.auth.dependencies import RedisDep
from app.modules.projects.dependencies import ProjectRepoDep


def get_asset_service(
    project_repo: ProjectRepoDep,
    redis: RedisDep,
) -> AssetService:
    """Provide AssetService wired with ProjectRepository and RedisManager."""
    return AssetService(project_repo=project_repo, redis=redis)


AssetServiceDep = Annotated[AssetService, Depends(get_asset_service)]
