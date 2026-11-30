from fastapi import APIRouter

from app.core.config import settings
from app.modules.agencies.router import router as agencies_router
from app.modules.assets.router import router as assets_router
from app.modules.auth.router import router as auth_router
from app.modules.projects.router import router as projects_router

api_v1_router = APIRouter(prefix=settings.API_V1_PREFIX)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(agencies_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(assets_router)
