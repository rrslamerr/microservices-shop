from fastapi import APIRouter

from app.api.routers import order

api_router = APIRouter()

api_router.include_router(order.router)
