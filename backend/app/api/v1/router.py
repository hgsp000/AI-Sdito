from fastapi import APIRouter

from app.api.v1.endpoints import auth, projects, roles, system, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(projects.router)
api_router.include_router(projects.drama_router)
api_router.include_router(system.router)
