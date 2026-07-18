from pathlib import Path

from aiogram import Bot
from fastapi import FastAPI
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.services.yookassa_client import YooKassaClient
from app.web.routes import pay, webhook

TEMPLATES_DIR = Path(__file__).parent / "templates"


def create_web_app(
    *,
    bot: Bot,
    bot_username: str,
    yookassa: YooKassaClient,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> FastAPI:
    app = FastAPI(title="Subscription payment")

    app.state.bot = bot
    app.state.bot_username = bot_username
    app.state.yookassa = yookassa
    app.state.session_factory = session_factory
    app.state.settings = settings
    app.state.templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    app.include_router(pay.router)
    app.include_router(webhook.router)

    return app
