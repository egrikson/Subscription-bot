import logging
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.keyboards import tariff_keyboard
from app.models import User
from app.services.subscriptions import kick_user
from app.utils import utcnow

logger = logging.getLogger(__name__)


async def warn_expiring_job(
    bot: Bot, session_factory: async_sessionmaker[AsyncSession], warn_before_days: int
) -> None:
    now = utcnow()
    cutoff = now + timedelta(days=warn_before_days)

    async with session_factory() as session:
        users = await session.scalars(
            select(User).where(
                User.subscription_end.is_not(None),
                User.subscription_end <= cutoff,
                User.subscription_end > now,
                User.warned_before_end_sent_at.is_(None),
            )
        )
        for user in list(users):
            try:
                await bot.send_message(
                    user.tg_id,
                    f"Ваша подписка истекает {user.subscription_end:%d.%m.%Y %H:%M} (UTC) "
                    f"— через {warn_before_days} дн. или меньше. Продлите, чтобы не потерять доступ к каналу.",
                    reply_markup=tariff_keyboard(),
                )
            except TelegramForbiddenError:
                logger.warning("User %s blocked the bot, could not send expiry warning", user.tg_id)
            user.warned_before_end_sent_at = now
        await session.commit()


async def expire_and_kick_job(
    bot: Bot, session_factory: async_sessionmaker[AsyncSession], channel_id: int
) -> None:
    now = utcnow()

    async with session_factory() as session:
        users = await session.scalars(
            select(User).where(
                User.subscription_end.is_not(None),
                User.subscription_end < now,
                User.is_in_channel.is_(True),
            )
        )
        for user in list(users):
            await kick_user(
                bot,
                session,
                channel_id,
                user,
                notify_text=(
                    "Ваша подписка истекла, и вы были удалены из канала. "
                    "Чтобы вернуться, продлите подписку:"
                ),
            )


def setup_scheduler(
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        warn_expiring_job,
        "interval",
        minutes=settings.scheduler_interval_minutes,
        args=[bot, session_factory, settings.warn_before_days],
        id="warn_expiring",
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        expire_and_kick_job,
        "interval",
        minutes=settings.scheduler_interval_minutes,
        args=[bot, session_factory, settings.channel_id],
        id="expire_kick",
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    return scheduler
