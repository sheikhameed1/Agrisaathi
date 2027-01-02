"""Combined API v1 router."""

from fastapi import APIRouter

from app.api.v1 import auth, chat_actions, decisions, health, location, market_weather, plots, settings

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(plots.router)
api_v1_router.include_router(location.router)
api_v1_router.include_router(market_weather.router)
api_v1_router.include_router(decisions.router)
api_v1_router.include_router(chat_actions.router)
api_v1_router.include_router(settings.router)
