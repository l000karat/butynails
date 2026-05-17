from aiogram import Router

from .admin import router as admin_router
from .booking import router as booking_router
from .common import router as common_router
from .extras import router as extras_router
from .subscription import router as subscription_router


def setup_routers() -> Router:
    """Регистрирует все роутеры."""
    root = Router()
    root.include_router(common_router)
    root.include_router(subscription_router)
    root.include_router(extras_router)
    root.include_router(booking_router)
    root.include_router(admin_router)
    return root
