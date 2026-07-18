import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from dateutil.relativedelta import relativedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards import tariff_keyboard
from app.models import User
from app.utils import utcnow

logger = logging.getLogger(__name__)


async def extend_subscription(session: AsyncSession, user: User, months: int) -> None:
    """Продлевает подписку от max(сейчас, текущий конец), чтобы не терять уже
    оплаченное время при досрочном продлении. Используется и вебхуком оплаты,
    и (косвенно, через новую оплату) обычным потоком "Оплата"/"Продлить"."""
    now = utcnow()
    base = user.subscription_end if (user.subscription_end and user.subscription_end > now) else now
    user.subscription_end = base + relativedelta(months=months)
    user.warned_before_end_sent_at = None
    user.is_in_channel = True
    await session.commit()


async def kick_user(bot: Bot, session: AsyncSession, channel_id: int, user: User, notify_text: str) -> None:
    """Удаляет пользователя из канала без перманентного бана (ban + unban) и
    сообщает ему об этом в чате. Используется планировщиком для просроченных подписок."""
    try:
        await bot.ban_chat_member(channel_id, user.tg_id)
        await bot.unban_chat_member(channel_id, user.tg_id, only_if_banned=True)
    except TelegramBadRequest:
        logger.warning("Failed to kick user %s from channel %s", user.tg_id, channel_id, exc_info=True)
        return  # is_in_channel остаётся True — следующий прогон планировщика повторит попытку

    user.is_in_channel = False
    await session.commit()

    try:
        await bot.send_message(user.tg_id, notify_text, reply_markup=tariff_keyboard())
    except TelegramForbiddenError:
        pass  # пользователь заблокировал бота — статус в БД всё равно обновлён
