from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    admin_prints,
    auth,
    health,
    items,
    print_errors,
    printers,
    prints,
    users,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(items.router)
api_router.include_router(printers.router)
api_router.include_router(admin.router)
api_router.include_router(prints.router)
api_router.include_router(admin_prints.router)
api_router.include_router(print_errors.router)
