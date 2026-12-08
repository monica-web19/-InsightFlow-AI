from fastapi import APIRouter

from app.api.routes.analyst import router as analyst_router
from app.api.routes.auth import router as auth_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.datasets import router as datasets_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.project_tools import router as project_tools_router
from app.api.routes.settings import router as settings_router
from app.api.routes.support import router as support_router
from app.api.routes.workspaces import router as workspaces_router

api_router = APIRouter(prefix="/api")
api_router.include_router(auth_router)
api_router.include_router(dashboard_router)
api_router.include_router(workspaces_router)
api_router.include_router(datasets_router)
api_router.include_router(project_tools_router)
api_router.include_router(analyst_router)
api_router.include_router(notifications_router)
api_router.include_router(settings_router)
api_router.include_router(support_router)
