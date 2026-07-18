import asyncio
import logging
from pathlib import Path

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers import history, payment, start
from app.config import get_settings
from app.db import create_engine, init_models
from app.scheduler import setup_scheduler
from app.services.yookassa_client import YooKassaClient
from app.web.app import create_web_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _ensure_sqlite_dir(database_url: str) -> None:
    if not database_url.startswith("sqlite"):
        return
    db_path = database_url.split("///", 1)[-1]
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)


async def main() -> None:
    settings = get_settings()
    _ensure_sqlite_dir(settings.database_url)

    engine, session_factory = create_engine(settings.database_url)
    await init_models(engine)

    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    logger.info("Bot started as @%s", me.username)

    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(start.router)
    dp.include_router(payment.router)
    dp.include_router(history.router)
    dp["session_factory"] = session_factory
    dp["settings"] = settings

    yookassa = YooKassaClient(settings.yookassa_shop_id, settings.yookassa_secret_key)
    web_app = create_web_app(
        bot=bot,
        bot_username=me.username,
        yookassa=yookassa,
        session_factory=session_factory,
        settings=settings,
    )
    server = uvicorn.Server(
        uvicorn.Config(web_app, host=settings.web_host, port=settings.web_port, log_level="info")
    )

    scheduler = setup_scheduler(bot, session_factory, settings)
    try:
        await asyncio.gather(
            dp.start_polling(bot, handle_signals=False),
            server.serve(),
        )
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
